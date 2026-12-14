import asyncio
import base64
import ipaddress
import json
import logging
import os
import re
import secrets
import threading
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from collections import OrderedDict
from time import monotonic
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID, uuid4

import httpx
import redis
import stripe
from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response, StreamingResponse
from kombu.exceptions import OperationalError as BrokerError
from psycopg import Error as DatabaseError
from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb
from pydantic import Field, field_validator

from .access import (
    COOKIE,
    PASSWORDS,
    check_origin,
    check_password,
    oauth_state_matches,
    session_cookie,
    user_for,
    workspace_access,
)
from .billing import (
    PLANS,
    PlanScopeExceeded,
    ProviderName,
    authenticated_body,
    charge_run,
    check_table_limit,
    checkout,
    enforce_design_partner_scope,
    limits,
    monitor_limit,
    normal_event,
    persist_event,
)
from .bundle import MAX_UPLOAD, read_bundle
from .db import add_workspace, digest, migrate, transaction
from .demo import DEMO_NAMES, NOW, demo_bundle
from .engine import analyze
from .exports import html_workpaper, pdf_page, pdf_workpaper
from .live import CaptureConfig, iam_policy
from .model import AnalysisOptions, Model
from .observability import install
from .signing import key_from_env, sign, verify
from .timestamp import verify_timestamp
from .worker import run_scan

log = logging.getLogger("uvicorn.error")
PROD = os.environ.get("APP_ENV") == "production"
_local_rate_lock = threading.Lock()
_local_rate_windows: OrderedDict[str, tuple[float, int]] = OrderedDict()
_LOCAL_RATE_WINDOW_LIMIT = 4096


@lru_cache
def redis_client():
    return redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
                                socket_timeout=2, socket_connect_timeout=2)


def _local_rate_count(key: str, seconds: int) -> int:
    """Bounded per-process fallback for non-sensitive public demo traffic."""
    now = monotonic()
    with _local_rate_lock:
        expired = [identity for identity, (expires, _) in _local_rate_windows.items() if expires <= now]
        for identity in expired:
            _local_rate_windows.pop(identity, None)
        expires, count = _local_rate_windows.get(key, (now + seconds, 0))
        count += 1
        _local_rate_windows[key] = (expires, count)
        _local_rate_windows.move_to_end(key)
        while len(_local_rate_windows) > _LOCAL_RATE_WINDOW_LIMIT:
            _local_rate_windows.popitem(last=False)
        return count


def rate(bucket, cap, seconds=60, request: Request | None = None, *, local_fallback=False):
    try:
        if request is not None:
            peer = request.client.host if request.client else "unknown"
            forwarded = request.headers.get("x-forwarded-for", "")
            try:
                peer = str(ipaddress.ip_address(forwarded.strip())) if forwarded else str(ipaddress.ip_address(peer))
            except ValueError:
                peer = "unknown"
            bucket = f"{bucket}:{digest(peer)}"
        key = f"ledger:rate:{bucket}:{int(datetime.now(UTC).timestamp()) // seconds}"
        with redis_client().pipeline() as pipeline:
            count, _ = pipeline.incr(key).expire(key, seconds + 1).execute()
        if count > cap:
            raise HTTPException(429, "Rate limit reached", headers={"Retry-After": str(seconds)})
    except redis.RedisError as error:
        if local_fallback:
            fallback_count = _local_rate_count(key, seconds)
            if fallback_count > cap:
                raise HTTPException(429, "Rate limit reached", headers={"Retry-After": str(seconds)}) from error
            return
        if PROD or bucket.startswith("account:"):
            raise HTTPException(503, "Rate-limiting service is unavailable") from error


@asynccontextmanager
async def lifespan(_):
    key_from_env()
    if os.environ.get("DATABASE_URL"):
        await asyncio.to_thread(migrate)
    yield


app = FastAPI(title="Bergscope", version="0.1.0", lifespan=lifespan,
              docs_url=None if PROD else "/docs", redoc_url=None, openapi_url=None if PROD else "/openapi.json")
install(app)
api = APIRouter(prefix="/api")


@app.get("/health")
def health():
    try:
        if os.environ.get("DATABASE_URL"):
            with transaction() as tx:
                tx.execute("SELECT 1")
            redis_client().ping()
        return {"status": "ready", "database": bool(os.environ.get("DATABASE_URL"))}
    except (DatabaseError, redis.RedisError, OSError):
        return JSONResponse({"status": "degraded"}, status_code=503)


async def bounded(request, limit):
    length = request.headers.get("content-length")
    if length and (not length.isdecimal() or int(length) > limit):
        raise HTTPException(413, "Input exceeds the size limit")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > limit:
            raise HTTPException(413, "Input exceeds the size limit")
        data.extend(chunk)
    return bytes(data)


def public_key():
    return key_from_env().public_key().public_bytes_raw()


def trusted_keys():
    extra = os.environ.get("HISTORICAL_REPORT_PUBLIC_KEYS", "").split(",")
    return (public_key(), *(base64.b64decode(value) for value in extra if value))


def sandbox_report(name):
    payload = analyze(read_bundle(demo_bundle(name)), AnalysisOptions())
    return sign(payload, key_from_env(), issued_at=NOW)


def public_download(report, kind):
    if kind == "json":
        return JSONResponse(report, headers={"Content-Disposition": 'attachment; filename="ledger-proof.json"'})
    if kind == "html":
        return Response(html_workpaper(report), media_type="text/html",
                        headers={"Content-Disposition": 'attachment; filename="ledger-workpaper.html"'})
    if kind == "pdf":
        return Response(pdf_workpaper(report), media_type="application/pdf",
                        headers={"Content-Disposition": 'attachment; filename="ledger-workpaper.pdf"'})
    raise HTTPException(404, "Unknown export format")


def require_scenario(name):
    if name not in DEMO_NAMES:
        raise HTTPException(404, "Unknown sandbox scenario")


@api.get("/demo/{name}")
def sandbox(name: str, request: Request):
    require_scenario(name)
    rate("sandbox", 240, request=request, local_fallback=True)
    return sandbox_report(name)


@api.get("/demo/{name}/bundle")
def sample_bundle(name: str, request: Request):
    require_scenario(name)
    rate("sandbox", 240, request=request, local_fallback=True)
    return Response(demo_bundle(name), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="iceberg-{name}.zip"'})


@api.get("/demo/{name}/export/{kind}")
def sandbox_export(name: str, kind: str, request: Request):
    require_scenario(name)
    rate("sandbox", 240, request=request, local_fallback=True)
    return public_download(sandbox_report(name), kind)


@api.post("/verify")
async def verify_export(request: Request):
    rate("verify", 200, request=request)
    try:
        raw = await bounded(request, 16 * 1024**2)
        report = json.loads(raw)
        if not isinstance(report, dict):
            raise TypeError("Expected envelope")
        result = await asyncio.to_thread(verify, report, trusted_keys())
    except (ValueError, TypeError, RecursionError):
        raise HTTPException(400, "Invalid report JSON") from None
    return result


@api.get("/verify/{fingerprint}")
def lookup_verify(fingerprint: str, request: Request):
    rate("verify", 200, request=request)
    if not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
        raise HTTPException(400, "Use a 64-character lowercase SHA-256 fingerprint")
    for scenario in DEMO_NAMES:
        demo = sandbox_report(scenario)
        if secrets.compare_digest(demo["fingerprint"], fingerprint):
            return {"fingerprint": fingerprint, "registered": True, "source": "Sandbox fixture",
                    "issuedAt": demo["issuedAt"], "observedAt": None}
    if os.environ.get("DATABASE_URL"):
        with transaction() as tx:
            row = tx.execute("SELECT issued_at,observed_at FROM receipts WHERE fingerprint=%s",
                             (fingerprint,)).fetchone()
        if row:
            return {"fingerprint": fingerprint, "registered": True, "source": "Ledger receipt",
                    "issuedAt": row["issued_at"], "observedAt": row["observed_at"]}
    return {"fingerprint": fingerprint, "registered": False}


class TimestampSubmission(Model):
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    response: str = Field(max_length=90_000)


class ContactSubmission(Model):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=254)
    company: str = Field(default="", max_length=160)
    topic: Literal["Iceberg storage review", "Design-partner pilot", "Security and evidence boundary",
                   "Workspace or billing support", "Other product question"]
    message: str = Field(min_length=12, max_length=3000)
    website: str = Field(default="", max_length=200)

    @field_validator("name", "company", "message")
    @classmethod
    def trim_contact_text(cls, value):
        return value.strip()

    @field_validator("name")
    @classmethod
    def require_contact_name(cls, value):
        if len(value.strip()) < 2:
            raise ValueError("Enter your name")
        return value.strip()

    @field_validator("message")
    @classmethod
    def require_useful_contact_message(cls, value):
        if len(value.strip()) < 12:
            raise ValueError("Please add a little more detail")
        return value.strip()

    @field_validator("email")
    @classmethod
    def clean_contact_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email")
        return value


@api.post("/contact", status_code=202)
def contact(request: Request, data: ContactSubmission):
    check_origin(request)
    rate("contact", 5, 3600, request=request)
    if data.website:
        return {"accepted": True}
    api_key = os.environ.get("RESEND_API_KEY")
    sender = os.environ.get("EMAIL_FROM")
    if not api_key or not sender:
        raise HTTPException(503, "The contact form is temporarily unavailable. Email hello@bergscope.com instead.")
    message = "\n".join((f"Name: {data.name}", f"Work email: {data.email}",
                          f"Company: {data.company or 'Not provided'}", f"Topic: {data.topic}", "",
                          data.message))
    try:
        response = httpx.post("https://api.resend.com/emails", headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        }, json={"from": sender, "to": ["hello@bergscope.com"], "reply_to": data.email,
                "subject": "Bergscope contact: " + data.topic, "text": message}, timeout=10)
        response.raise_for_status()
    except httpx.HTTPError:
        log.warning("Contact message delivery failed")
        raise HTTPException(503, "We could not send your message. Please email hello@bergscope.com.") from None
    return {"accepted": True}


@api.post("/verify-timestamp")
def public_timestamp(data: TimestampSubmission, request: Request):
    rate("timestamp", 30, request=request)
    anchors = os.environ.get("RFC3161_TRUSTED_CA_PEM")
    if not anchors:
        raise HTTPException(503, "No independent timestamp authority is configured")
    try:
        return verify_timestamp(data.fingerprint, data.response, anchors)
    except ValueError:
        raise HTTPException(400, "Malformed timestamp response") from None
    except OSError:
        raise HTTPException(503, "Timestamp verifier is unavailable") from None


class Credentials(Model):
    email: str = Field(max_length=254)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value):
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email")
        return value.lower()


class Signup(Credentials):
    workspace: str = Field(min_length=2, max_length=100)
    website: str = Field(default="", max_length=200)
    legal_acceptance: Literal[True] = Field(description="Acceptance of the current Terms and acknowledgment of the Privacy notice")


TERMS_VERSION = "2026-12-12"
PRIVACY_VERSION = "2026-12-12"


def auth_rate():
    rate("account:global", 120)


@api.post("/auth/signup")
def signup(request: Request, data: Signup):
    check_origin(request)
    auth_rate()
    rate("account:signup:" + digest(data.email), 4, 3600)
    if data.website or os.environ.get("REGISTRATION_ENABLED", "true") != "true":
        raise HTTPException(403, "Registration is unavailable")
    user_id = uuid4()
    try:
        with transaction() as tx:
            tx.execute("INSERT INTO users(id,email,password_hash) VALUES (%s,%s,%s)",
                       (user_id, data.email, PASSWORDS.hash(data.password)))
            tx.execute("INSERT INTO user_legal_acceptances(user_id,terms_version,privacy_version) VALUES (%s,%s,%s)",
                       (user_id, TERMS_VERSION, PRIVACY_VERSION))
            workspace = add_workspace(tx, user_id, data.workspace)
            response = JSONResponse({"workspace": str(workspace)}, status_code=201)
            tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'workspace_created')", (workspace,))
            session_cookie(response, tx, user_id)
    except UniqueViolation:
        raise HTTPException(409, "Unable to register this email") from None
    return response


@api.post("/auth/login")
def login(request: Request, data: Credentials):
    check_origin(request)
    auth_rate()
    rate("account:login:" + digest(data.email), 8, 600)
    with transaction() as tx:
        user = tx.execute("SELECT id,password_hash FROM users WHERE email=%s", (data.email,)).fetchone()
        if not check_password(user["password_hash"] if user else None, data.password):
            raise HTTPException(401, "Email or password is incorrect")
        response = JSONResponse({"signedIn": True})
        session_cookie(response, tx, user["id"])
    return response


@api.get("/auth/providers")
def providers():
    return {"github": bool(os.environ.get("GITHUB_CLIENT_ID") and os.environ.get("GITHUB_CLIENT_SECRET"))}


@api.get("/auth/github")
def github_start(signup: bool = False, legal_acceptance: bool = False):
    auth_rate()
    if signup and not legal_acceptance:
        raise HTTPException(400, "Accept the Terms and acknowledge the Privacy notice before creating an account")
    client = os.environ.get("GITHUB_CLIENT_ID")
    if not client:
        raise HTTPException(503, "GitHub sign-in is unavailable")
    origin = os.environ.get("APP_ORIGIN", "http://localhost:3000")
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    import hashlib
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    query = urlencode({"client_id": client, "scope": "user:email", "state": state,
                       "redirect_uri": f"{origin}/api/auth/github/callback",
                       "code_challenge": challenge, "code_challenge_method": "S256"})
    response = RedirectResponse("https://github.com/login/oauth/authorize?" + query, status_code=303)
    for name, value in (("ledger_oauth_state", state), ("ledger_oauth_verifier", verifier)):
        response.set_cookie(name, value, max_age=600, secure=origin.startswith("https:"),
                            httponly=True, samesite="lax")
    if signup and legal_acceptance:
        response.set_cookie("ledger_oauth_legal", state, max_age=600, secure=origin.startswith("https:"),
                            httponly=True, samesite="lax")
    return response


@api.get("/auth/github/callback")
def github_finish(request: Request, code: str, state: str):
    auth_rate()
    if not oauth_state_matches(request, state):
        raise HTTPException(403, "OAuth state expired or invalid")
    origin = os.environ.get("APP_ORIGIN", "http://localhost:3000")
    try:
        token = httpx.post("https://github.com/login/oauth/access_token", data={
            "client_id": os.environ["GITHUB_CLIENT_ID"], "client_secret": os.environ["GITHUB_CLIENT_SECRET"],
            "code": code, "redirect_uri": f"{origin}/api/auth/github/callback",
            "code_verifier": request.cookies.get("ledger_oauth_verifier", ""),
        }, headers={"Accept": "application/json"}, timeout=10).raise_for_status().json()["access_token"]
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
        user = httpx.get("https://api.github.com/user", headers=headers, timeout=10).raise_for_status().json()
        emails = httpx.get("https://api.github.com/user/emails", headers=headers, timeout=10).raise_for_status().json()
        verified = next(item["email"].lower() for item in emails if item["primary"] and item["verified"])
    except (KeyError, StopIteration, ValueError, httpx.HTTPError):
        raise HTTPException(400, "GitHub did not return a verified account") from None
    try:
        with transaction() as tx:
            existing = tx.execute("SELECT id FROM users WHERE github_id=%s", (str(user["id"]),)).fetchone()
            if existing:
                identity = existing["id"]
            else:
                if os.environ.get("REGISTRATION_ENABLED", "true") != "true":
                    raise HTTPException(403, "Registration is unavailable")
                if request.cookies.get("ledger_oauth_legal") != state:
                    raise HTTPException(403, "Accept the Terms and acknowledge the Privacy notice before creating an account")
                identity = uuid4()
                tx.execute("INSERT INTO users(id,email,github_id) VALUES (%s,%s,%s)",
                           (identity, verified, str(user["id"])))
                tx.execute("INSERT INTO user_legal_acceptances(user_id,terms_version,privacy_version) VALUES (%s,%s,%s)",
                           (identity, TERMS_VERSION, PRIVACY_VERSION))
                workspace = add_workspace(tx, identity, "My workspace")
                tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'workspace_created')", (workspace,))
            response = RedirectResponse(origin + "/workspace", status_code=303)
            session_cookie(response, tx, identity)
    except UniqueViolation:
        raise HTTPException(409, "This email already uses password sign-in") from None
    response.delete_cookie("ledger_oauth_state")
    response.delete_cookie("ledger_oauth_verifier")
    response.delete_cookie("ledger_oauth_legal")
    return response


@api.post("/auth/logout")
def logout(request: Request):
    check_origin(request)
    token = request.cookies.get(COOKIE)
    if token:
        with transaction() as tx:
            tx.execute("DELETE FROM sessions WHERE digest=%s", (digest(token),))
    response = JSONResponse({"signedOut": True})
    response.delete_cookie(COOKIE)
    return response


@api.get("/auth/me")
def me(request: Request):
    user = user_for(request)
    with transaction() as tx:
        memberships = tx.execute(
            """SELECT workspaces.id, name, role FROM workspaces JOIN memberships
               ON memberships.workspace_id=workspaces.id WHERE user_id=%s ORDER BY name""", (user["id"],),
        ).fetchall()
    return {"email": user["email"], "workspaces": memberships}


class Label(Model):
    name: str = Field(min_length=2, max_length=100)


class Membership(Model):
    email: str = Field(min_length=3, max_length=254)
    role: Literal["admin", "member"]


@api.post("/workspaces", status_code=201)
def create_workspace(data: Label, request: Request):
    check_origin(request)
    user = user_for(request)
    rate("workspace-create:" + str(user["id"]), 8, 3600)
    with transaction() as tx:
        identity = add_workspace(tx, user["id"], data.name)
        tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'workspace_created')", (identity,))
    return {"id": identity}


@api.get("/workspaces/{workspace}/members")
def members(workspace: UUID, request: Request):
    workspace_access(request, workspace, allow_key=False)
    with transaction() as tx:
        return tx.execute("""SELECT users.id,users.email,memberships.role FROM memberships JOIN users
                             ON users.id=memberships.user_id WHERE workspace_id=%s ORDER BY email""",
                          (workspace,)).fetchall()


@api.post("/workspaces/{workspace}/members")
def add_member(workspace: UUID, data: Membership, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "owner", allow_key=False)
    rate("invitations:" + str(workspace), 20, 3600)
    token = secrets.token_urlsafe(32)
    with transaction() as tx:
        tx.execute("DELETE FROM invitations WHERE workspace_id=%s AND recipient=%s", (workspace, data.email.lower()))
        tx.execute("INSERT INTO invitations(digest,workspace_id,recipient,role) VALUES (%s,%s,%s,%s)",
                   (digest(token), workspace, data.email.lower(), data.role))
    return {"invitation": token, "expiresHours": 72}


class AcceptInvitation(Model):
    token: str = Field(min_length=30, max_length=80)


@api.post("/invitations/accept")
def accept_invitation(data: AcceptInvitation, request: Request):
    check_origin(request)
    user = user_for(request)
    rate("invitation-accept:" + str(user["id"]), 20, 3600)
    with transaction() as tx:
        invitation = tx.execute("""DELETE FROM invitations WHERE digest=%s AND recipient=%s AND expires_at>now()
                                  RETURNING workspace_id,role""", (digest(data.token), user["email"])).fetchone()
        if not invitation:
            raise HTTPException(404, "Invitation is expired or does not match the signed-in email")
        tx.execute("""INSERT INTO memberships(workspace_id,user_id,role) VALUES (%s,%s,%s)
                      ON CONFLICT(workspace_id,user_id) DO UPDATE SET role=excluded.role
                      WHERE memberships.role!='owner'""", (invitation["workspace_id"], user["id"], invitation["role"]))
    return {"workspace": invitation["workspace_id"]}


@api.delete("/workspaces/{workspace}/members/{identity}")
def remove_member(workspace: UUID, identity: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "owner", allow_key=False)
    with transaction() as tx:
        revoked = tx.execute("""DELETE FROM memberships WHERE workspace_id=%s AND user_id=%s AND role!='owner'
                                RETURNING user_id""", (workspace, identity)).fetchone()
        if revoked:
            tx.execute("DELETE FROM api_keys WHERE workspace_id=%s AND created_by=%s", (workspace, identity))
    return {"removed": bool(revoked)}


@api.get("/workspaces/{workspace}/keys")
def keys(workspace: UUID, request: Request):
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction() as tx:
        return tx.execute("""SELECT id,label,created_at,expires_at,last_used_at FROM api_keys
                            WHERE workspace_id=%s ORDER BY created_at DESC""",
                          (workspace,)).fetchall()


class ApiKeyRequest(Model):
    name: str = Field(min_length=2, max_length=100)
    expires_in_days: int = Field(default=90, ge=1, le=365)


@api.post("/workspaces/{workspace}/keys", status_code=201)
def create_key(workspace: UUID, data: ApiKeyRequest, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    user = user_for(request)
    token, identity = "il_" + secrets.token_urlsafe(32), uuid4()
    expires_at = datetime.now(UTC) + timedelta(days=data.expires_in_days)
    with transaction() as tx:
        tx.execute("""INSERT INTO api_keys(digest,workspace_id,created_by,id,label,expires_at)
                      VALUES (%s,%s,%s,%s,%s,%s)""",
                   (digest(token), workspace, user["id"], identity, data.name, expires_at))
    return {"id": identity, "token": token, "expires_at": expires_at}


@api.delete("/workspaces/{workspace}/keys/{identity}")
def revoke_key(workspace: UUID, identity: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction() as tx:
        return {"revoked": bool(tx.execute("DELETE FROM api_keys WHERE workspace_id=%s AND id=%s",
                                           (workspace, identity)).rowcount)}


@api.post("/iam")
def policy(data: CaptureConfig):
    rate("iam", 120)
    try:
        return iam_policy(data)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


def enqueue(workspace, kind, raw, config, scope):
    identity = uuid4()
    with transaction(workspace) as tx:
        if not charge_run(tx, workspace):
            raise HTTPException(402, "Monthly scan allowance reached. Review billing.")
        try:
            enforce_design_partner_scope(tx, workspace, scope)
        except PlanScopeExceeded as error:
            raise HTTPException(402, str(error)) from None
        tx.execute("""INSERT INTO runs(workspace_id,id,kind,status,bundle,config)
                      VALUES (%s,%s,%s,'queued',%s,%s)""", (workspace, identity, kind, raw, Jsonb(config)))
    try:
        run_scan.apply_async(args=[str(workspace), str(identity)], retry=False)
    except (BrokerError, redis.RedisError, OSError):
        log.warning("Scan queued in database and awaiting dispatcher recovery")
    return {"id": identity, "status": "queued"}


@api.post("/workspaces/{workspace}/scans/bundle", status_code=202)
async def upload(workspace: UUID, request: Request):
    check_origin(request)
    await asyncio.to_thread(workspace_access, request, workspace)
    await asyncio.to_thread(rate, "runs:" + str(workspace), 20)
    raw = await bounded(request, MAX_UPLOAD)
    if not raw.startswith(b"PK\x03\x04"):
        raise HTTPException(415, "Upload an Inspector ZIP metadata bundle")
    try:
        bundle = read_bundle(raw)
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "The uploaded ZIP is not a valid Inspector metadata bundle") from None
    with transaction(workspace) as tx:
        _, table_limit = limits(tx, workspace)
    try:
        check_table_limit(bundle, table_limit)
    except ValueError:
        raise HTTPException(402, f"This plan supports up to {table_limit} Iceberg tables per capture") from None
    return await asyncio.to_thread(enqueue, workspace, "offline", raw, {}, bundle.inventory.scope)


def check_live_config(workspace, config):
    if config.connection == "minio":
        allowed = os.environ.get("CUSTOMER_MINIO_SCOPE")
        current = f"{workspace}:{config.scope.bucket}/{config.scope.prefix}"
        if not allowed or current != allowed:
            raise HTTPException(403, "MinIO access requires an operator-assigned workspace and prefix")
    if config.connection == "aws" and not config.role_arn:
        raise HTTPException(422, "AWS scanning requires a read-only role ARN")


@api.post("/workspaces/{workspace}/scans/live", status_code=202)
def live_scan(workspace: UUID, config: CaptureConfig, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    check_live_config(workspace, config)
    rate("runs:" + str(workspace), 20)
    return enqueue(workspace, "live", None, config.model_dump(mode="json"), config.scope)


def get_run(workspace, identity, column="status"):
    with transaction(workspace) as tx:
        if column == "status":
            return tx.execute("SELECT status,error FROM runs WHERE workspace_id=%s AND id=%s",
                              (workspace, identity)).fetchone()
        if column == "bundle":
            return tx.execute("SELECT status,bundle FROM runs WHERE workspace_id=%s AND id=%s",
                              (workspace, identity)).fetchone()
        return tx.execute("SELECT status,report,error FROM runs WHERE workspace_id=%s AND id=%s",
                          (workspace, identity)).fetchone()


@api.get("/workspaces/{workspace}/scans")
def scans(workspace: UUID, request: Request):
    workspace_access(request, workspace)
    with transaction(workspace) as tx:
        return tx.execute("""SELECT id,kind,status,error,created_at,report->'payload'->'summary' AS summary
                             FROM runs WHERE workspace_id=%s ORDER BY created_at DESC LIMIT 100""",
                          (workspace,)).fetchall()


@api.get("/workspaces/{workspace}/scans/{identity}")
def read_scan(workspace: UUID, identity: UUID, request: Request):
    workspace_access(request, workspace)
    row = get_run(workspace, identity, "report")
    if not row:
        raise HTTPException(404, "Scan not found")
    return row


@api.get("/workspaces/{workspace}/scans/{identity}/stream")
async def stream_scan(workspace: UUID, identity: UUID, request: Request):
    await asyncio.to_thread(workspace_access, request, workspace)
    rate("events:" + str(workspace), 40)
    if not await asyncio.to_thread(get_run, workspace, identity):
        raise HTTPException(404, "Scan not found")

    async def events():
        previous = None
        for _ in range(45):
            if await request.is_disconnected():
                return
            row = await asyncio.to_thread(get_run, workspace, identity)
            if row != previous:
                yield f"event: scan\ndata: {json.dumps(row)}\n\n"
                previous = row
            if not row or row["status"] in {"failed", "completed"}:
                return
            yield ": keepalive\n\n"
            await asyncio.sleep(1)
    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@api.get("/workspaces/{workspace}/scans/{identity}/export/{kind}")
def export_scan(workspace: UUID, identity: UUID, kind: str, request: Request):
    workspace_access(request, workspace)
    if kind == "bundle":
        row = get_run(workspace, identity, "bundle")
        if not row or row["status"] != "completed":
            raise HTTPException(404, "Completed source bundle not found")
        return Response(bytes(row["bundle"]), media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="source-bundle.zip"'})
    row = get_run(workspace, identity, "report")
    if not row or not row["report"]:
        raise HTTPException(404, "Completed report not found")
    return public_download(row["report"], kind)


@api.post("/workspaces/{workspace}/scans/{identity}/publish")
def publish_receipt(workspace: UUID, identity: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    row = get_run(workspace, identity, "report")
    if not row or not row["report"]:
        raise HTTPException(404, "Completed report not found")
    report = row["report"]
    with transaction() as tx:
        tx.execute("""INSERT INTO receipts(fingerprint,issued_at,public_key) VALUES (%s,%s,%s)
                      ON CONFLICT DO NOTHING""", (report["fingerprint"], report["issuedAt"], report["publicKey"]))
    return {"fingerprint": report["fingerprint"], "registered": True}


class Monitor(Model):
    name: str = Field(min_length=2, max_length=100)
    schedule_hours: int = Field(default=24, ge=1, le=168)
    config: CaptureConfig


@api.get("/workspaces/{workspace}/monitors")
def monitors(workspace: UUID, request: Request):
    workspace_access(request, workspace)
    with transaction(workspace) as tx:
        return tx.execute("""SELECT m.id,m.name,m.schedule_hours,m.next_run,m.enabled,
                                    CASE WHEN b.plan='design_partner' AND b.status IN ('active','trialing','on_trial','trial')
                                         AND s.workspace_id IS NULL THEN 'needs_confirmation'
                                         WHEN b.plan='design_partner' AND b.status IN ('active','trialing','on_trial','trial')
                                         AND (m.config->'scope'->>'bucket' <> s.bucket
                                              OR m.config->'scope'->>'prefix' <> s.prefix)
                                         THEN 'outside_scope' ELSE 'allowed' END AS scope_state
                             FROM monitors m
                             LEFT JOIN billing_accounts b ON b.workspace_id=m.workspace_id
                             LEFT JOIN workspace_plan_scopes s ON s.workspace_id=m.workspace_id
                             WHERE m.workspace_id=%s ORDER BY m.next_run""", (workspace,)).fetchall()


@api.post("/workspaces/{workspace}/monitors", status_code=201)
def monitor(workspace: UUID, data: Monitor, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    check_live_config(workspace, data.config)
    identity = uuid4()
    with transaction(workspace) as tx:
        tx.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (workspace,))
        allowed_monitors = monitor_limit(tx, workspace)
        try:
            enforce_design_partner_scope(tx, workspace, data.config.scope)
        except PlanScopeExceeded as error:
            raise HTTPException(402, str(error)) from None
        count = tx.execute("SELECT count(*) AS n FROM monitors WHERE workspace_id=%s AND enabled",
                           (workspace,)).fetchone()["n"]
        if count >= allowed_monitors:
            raise HTTPException(402, "Monitor limit reached")
        tx.execute("""INSERT INTO monitors(workspace_id,id,name,config,schedule_hours)
                      VALUES (%s,%s,%s,%s,%s)""",
                   (workspace, identity, data.name, Jsonb(data.config.model_dump(mode="json")), data.schedule_hours))
    return {"id": identity}


@api.delete("/workspaces/{workspace}/monitors/{identity}")
def disable_monitor(workspace: UUID, identity: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        tx.execute("UPDATE monitors SET enabled=false WHERE workspace_id=%s AND id=%s", (workspace, identity))
    return {"disabled": True}


@api.get("/workspaces/{workspace}/alerts")
def alerts(workspace: UUID, request: Request):
    workspace_access(request, workspace)
    with transaction(workspace) as tx:
        return tx.execute("""SELECT run_id,kind,detail,created_at FROM alerts WHERE workspace_id=%s
                             ORDER BY created_at DESC LIMIT 100""", (workspace,)).fetchall()


@api.get("/workspaces/{workspace}/analytics")
def analytics(workspace: UUID, request: Request):
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        events = tx.execute("""SELECT name,count(*) AS count FROM telemetry WHERE workspace_id=%s GROUP BY name""",
                            (workspace,)).fetchall()
        activity = tx.execute("""SELECT date_trunc('day',happened_at) AS day,count(*) AS runs FROM telemetry
                                 WHERE workspace_id=%s AND name='scan_completed' AND happened_at>=now()-interval '90 days'
                                 GROUP BY 1 ORDER BY 1""", (workspace,)).fetchall()
        conversion = tx.execute("""SELECT extract(epoch FROM (min(t.happened_at)-w.created_at))::int AS time_to_value
                                   FROM workspaces w LEFT JOIN telemetry t ON t.workspace_id=w.id
                                   AND t.name='scan_completed' WHERE w.id=%s GROUP BY w.created_at""",
                                (workspace,)).fetchone()
        retention = tx.execute("""SELECT count(DISTINCT date_trunc('week',happened_at)) AS active_weeks,
                                  count(DISTINCT date_trunc('day',happened_at)) AS active_days
                                  FROM telemetry WHERE workspace_id=%s AND name='scan_completed'
                                  AND happened_at >= now()-interval '90 days'""", (workspace,)).fetchone()
    return {"events": events, "activity": activity, "timeToValueSeconds": conversion["time_to_value"],
            "retention90Days": retention}


class Checkout(Model):
    provider: ProviderName
    plan: Literal["design_partner", "platform", "enterprise"]


class BillingProfile(Model):
    buyer_name: str = Field(min_length=2, max_length=180)
    country: str = Field(pattern=r"^[A-Z]{2}$")
    tax_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9 ./-]{3,40}$")


@api.post("/billing/{provider}/webhook")
async def billing_webhook(provider: ProviderName, request: Request):
    raw = await bounded(request, 512 * 1024)
    try:
        body = authenticated_body(provider, raw, request.headers)
        event = normal_event(provider, body, raw, request.headers)
    except KeyError:
        raise HTTPException(400, "Invalid billing request") from None
    except LookupError:
        raise HTTPException(503, "Billing provider is unavailable") from None
    except (ValueError, TypeError, stripe.SignatureVerificationError):
        raise HTTPException(400, "Invalid billing request") from None
    if event:
        await asyncio.to_thread(persist_event, provider, event)
    return {"received": True}


@api.get("/workspaces/{workspace}/billing")
def billing(workspace: UUID, request: Request):
    workspace_access(request, workspace, "owner", allow_key=False)
    with transaction(workspace) as tx:
        data = tx.execute("SELECT provider,status,plan FROM billing_accounts WHERE workspace_id=%s",
                          (workspace,)).fetchone()
        invoices = tx.execute("""SELECT provider,provider_invoice,currency,minor_amount,paid_at FROM invoices
                                 WHERE workspace_id=%s ORDER BY paid_at DESC LIMIT 100""", (workspace,)).fetchall()
        profile = tx.execute("SELECT buyer_name,country,tax_id FROM billing_profiles WHERE workspace_id=%s",
                             (workspace,)).fetchone()
        scope = tx.execute("SELECT bucket,prefix,bound_at FROM workspace_plan_scopes WHERE workspace_id=%s",
                           (workspace,)).fetchone()
        maximum, table_limit = limits(tx, workspace)
        allowed_monitors = monitor_limit(tx, workspace)
    enabled = [provider for provider in ("stripe", "paddle", "dodo")
               if all(os.environ.get(f"{provider.upper()}_PRICE_{plan.upper()}") for plan in PLANS)]
    return {"account": data, "runLimit": maximum, "tableLimit": table_limit,
            "monitorLimit": allowed_monitors, "providers": enabled,
            "invoices": invoices, "profile": profile, "scope": scope}


@api.post("/workspaces/{workspace}/billing/profile")
def billing_profile(workspace: UUID, data: BillingProfile, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "owner", allow_key=False)
    with transaction(workspace) as tx:
        tx.execute("""INSERT INTO billing_profiles(workspace_id,buyer_name,country,tax_id) VALUES (%s,%s,%s,%s)
                      ON CONFLICT(workspace_id) DO UPDATE SET buyer_name=excluded.buyer_name,
                      country=excluded.country,tax_id=excluded.tax_id""",
                   (workspace, data.buyer_name, data.country, data.tax_id))
    return {"saved": True}


@api.post("/workspaces/{workspace}/billing/checkout")
def start_checkout(workspace: UUID, data: Checkout, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "owner", allow_key=False)
    rate("checkout:" + str(workspace), 10)
    try:
        url = checkout(data.provider, data.plan, workspace, user_for(request)["email"])
    except (LookupError, httpx.HTTPError, stripe.StripeError):
        raise HTTPException(503, "Billing checkout is unavailable") from None
    with transaction(workspace) as tx:
        tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'upgrade_started')", (workspace,))
    return {"url": url}


@api.post("/workspaces/{workspace}/billing/portal")
def billing_portal(workspace: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "owner", allow_key=False)
    with transaction(workspace) as tx:
        account = tx.execute("SELECT provider,customer FROM billing_accounts WHERE workspace_id=%s",
                             (workspace,)).fetchone()
    if not account or not account["customer"]:
        raise HTTPException(404, "A billed subscription is required")
    if account["provider"] != "stripe":
        raise HTTPException(409, "Use the management link on the merchant-of-record receipt")
    try:
        result = stripe.StripeClient(os.environ["STRIPE_SECRET_KEY"]).v1.billing_portal.sessions.create({
            "customer": account["customer"], "return_url": os.environ["APP_ORIGIN"] + "/workspace",
        })
        return {"url": result.url}
    except (KeyError, stripe.StripeError):
        raise HTTPException(503, "Billing portal unavailable") from None


@api.get("/workspaces/{workspace}/billing/invoices/{provider}/{identity}")
def invoice_pdf(workspace: UUID, provider: ProviderName, identity: str, request: Request):
    workspace_access(request, workspace, "owner", allow_key=False)
    with transaction(workspace) as tx:
        invoice = tx.execute("""SELECT * FROM invoices WHERE workspace_id=%s AND provider=%s AND provider_invoice=%s""",
                             (workspace, provider, identity)).fetchone()
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    result = pdf_page("Bergscope / Invoice workpaper", [
        f"Issuing billing provider: {provider}", f"Provider invoice reference: {identity}",
        f"Customer: {invoice['buyer_name']}", f"Buyer tax ID / GSTIN: {invoice['tax_id'] or 'Not supplied'}",
        f"Amount in minor units: {invoice['minor_amount']} {invoice['currency']}", f"Paid: {invoice['paid_at']}",
        "Use the billing provider's official receipt or tax invoice as the tax document.",
    ])
    return Response(result, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="billing-workpaper.pdf"'})


app.include_router(api)
