import asyncio
import base64
import hashlib
import ipaddress
import json
import logging
import os
import re
import secrets
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from time import monotonic
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID, uuid4

import httpx
import redis
import stripe
from fastapi import APIRouter, BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, RedirectResponse, Response, StreamingResponse
from kombu.exceptions import OperationalError as BrokerError
from psycopg import Error as DatabaseError
from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb
from pydantic import AwareDatetime, Field, field_validator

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
    MONTH_RESET_SQL,
    MONTH_START_SQL,
    PLANS,
    PlanScopeExceeded,
    ProviderName,
    account_has_paid_access,
    authenticated_body,
    charge_run,
    check_table_limit,
    checkout,
    dodo_customer_portal,
    enforce_design_partner_scope,
    limits,
    monitor_limit,
    normal_event,
    persist_event,
    provider_checkout_ready,
)
from .bundle import MAX_UPLOAD, read_bundle
from .compare import compare_reports
from .db import add_workspace, digest, migrate, transaction
from .demo import DEMO_NAMES, NOW, demo_bundle
from .engine import analyze
from .exports import (
    class_comparison_csv,
    comparison_csv,
    findings_csv,
    html_workpaper,
    lineage_comparison_csv,
    lineage_csv,
    pdf_page,
    pdf_workpaper,
    policy_comparison_csv,
    proof_comparison_csv,
    triage_csv,
)
from .live import CaptureConfig, connection_preflight, iam_policy, trust_policy
from .model import AnalysisOptions, Model
from .observability import install
from .signing import key_from_env, sign, verify, verify_review_packet
from .timestamp import verify_timestamp
from .worker import WORKER_HEARTBEAT_KEY, run_scan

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


@app.get("/live")
def live():
    """Report process liveness without waking external dependencies."""
    return {"status": "alive"}


@app.get("/health")
def health():
    database_configured = bool(os.environ.get("DATABASE_URL"))
    if database_configured:
        try:
            with transaction() as tx:
                tx.execute("SELECT 1")
        except (DatabaseError, OSError):
            return JSONResponse(
                {"status": "degraded", "database": True, "database_state": "unavailable",
                 "redis": "unknown", "worker": "unknown"},
                status_code=503,
            )
    try:
        redis_client().ping()
    except (redis.RedisError, OSError):
        return JSONResponse(
            {"status": "degraded", "database": database_configured,
             "database_state": "ready" if database_configured else "not_configured",
             "redis": "unavailable", "worker": "unknown"},
            status_code=503,
        )
    try:
        worker_heartbeat = redis_client().get(WORKER_HEARTBEAT_KEY)
    except (redis.RedisError, OSError):
        return JSONResponse(
            {"status": "degraded", "database": database_configured,
             "database_state": "ready" if database_configured else "not_configured",
             "redis": "unavailable", "worker": "unknown"},
            status_code=503,
        )
    if not worker_heartbeat:
        return JSONResponse(
            {"status": "degraded", "database": database_configured,
             "database_state": "ready" if database_configured else "not_configured",
             "redis": "ready", "worker": "stale"},
            status_code=503,
        )
    if isinstance(worker_heartbeat, bytes):
        worker_heartbeat = worker_heartbeat.decode("ascii", errors="replace")
    if isinstance(worker_heartbeat, str) and worker_heartbeat.startswith("degraded:"):
        try:
            recovery_failures = max(1, int(worker_heartbeat.partition(":")[2]))
        except ValueError:
            recovery_failures = 1
        return JSONResponse(
            {"status": "degraded", "database": database_configured,
             "database_state": "ready" if database_configured else "not_configured",
             "redis": "ready", "worker": "partial", "recovery_failures": recovery_failures},
            status_code=200,
        )
    return {"status": "ready", "database": database_configured,
            "database_state": "ready" if database_configured else "not_configured",
            "redis": "ready", "worker": "ready"}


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


def public_download(report, kind, path=None):
    if kind == "lineage-csv":
        return Response(lineage_csv(report, path), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="bergscope-lineage.csv"'})
    if kind == "triage-csv":
        return Response(triage_csv(report), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="bergscope-review-queue.csv"'})
    if kind == "csv":
        return Response(findings_csv(report), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="bergscope-findings.csv"'})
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
def sandbox_export(name: str, kind: str, request: Request, path: str | None = None):
    require_scenario(name)
    rate("sandbox", 240, request=request, local_fallback=True)
    return public_download(sandbox_report(name), kind, path)


@api.post("/verify")
async def verify_export(request: Request):
    rate("verify", 200, request=request)
    try:
        raw = await bounded(request, 16 * 1024**2)
        report = json.loads(raw)
        if not isinstance(report, dict):
            raise TypeError("Expected envelope")
        if "schema_version" in report:
            result = await asyncio.to_thread(verify_review_packet, report, trusted_keys())
        else:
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
                   "Workspace or billing support", "Product feedback", "Other product question"]
    message: str = Field(min_length=12, max_length=3000)
    rating: int | None = Field(default=None, ge=1, le=5)
    pilot_question: Literal["storage", "deletion", "monitoring", "unsure"] | None = None
    pilot_access: Literal["offline", "aws", "unsure"] | None = None
    pilot_timing: Literal["now", "month", "later"] | None = None
    campaign_source: Literal["hn", "reddit", "iceberg", "producthunt", "x", "linkedin", "directories", "general"] | None = None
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
    if data.rating is not None and data.topic != "Product feedback":
        raise HTTPException(422, "Ratings are available for product feedback only.")
    if any((data.pilot_question, data.pilot_access, data.pilot_timing)) and data.topic != "Design-partner pilot":
        raise HTTPException(422, "Pilot details are available for design-partner requests only.")
    rate("contact", 5, 3600, request=request)
    if data.website:
        return {"accepted": True}
    api_key = os.environ.get("RESEND_API_KEY")
    sender = os.environ.get("EMAIL_FROM")
    if not api_key or not sender:
        raise HTTPException(503, "The contact form is temporarily unavailable. Email hello@bergscope.com instead.")
    message = "\n".join((f"Name: {data.name}", f"Work email: {data.email}",
                          f"Company: {data.company or 'Not provided'}", f"Topic: {data.topic}", "",
                          *((f"Product rating: {data.rating}/5",) if data.rating is not None else ()),
                          *((f"Pilot question: {data.pilot_question or 'unspecified'}",
                             f"Capture preference: {data.pilot_access or 'unspecified'}",
                             f"Timing: {data.pilot_timing or 'unspecified'}") if data.topic == "Design-partner pilot" else ()),
                          *((f"Launch campaign source: {data.campaign_source}",) if data.campaign_source else ()),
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


CAMPAIGN_SOURCES = {"hn", "reddit", "iceberg", "producthunt", "x", "linkedin", "directories", "general"}


class Signup(Credentials):
    workspace: str = Field(min_length=2, max_length=100)
    website: str = Field(default="", max_length=200)
    legal_acceptance: Literal[True] = Field(description="Acceptance of the current Terms and acknowledgment of the Privacy notice")
    campaign_source: Literal["hn", "reddit", "iceberg", "producthunt", "x", "linkedin", "directories", "general"] | None = None


class ResetRequest(Model):
    email: str = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email")
        return value


class ResetComplete(Model):
    token: str = Field(min_length=40, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")
    password: str = Field(min_length=12, max_length=128)


def deliver_password_reset(email):
    """Send a short-lived reset link only to existing password accounts."""
    token = secrets.token_urlsafe(32)
    try:
        with transaction() as tx:
            user = tx.execute("SELECT id FROM users WHERE email=%s AND password_hash IS NOT NULL FOR UPDATE",
                              (email,)).fetchone()
            if not user:
                return
            # Keep previously delivered links valid if a later email fails.
            # Completing any valid link revokes all links for the account.
            tx.execute("DELETE FROM password_resets WHERE expires_at<=now()", ())
            tx.execute("INSERT INTO password_resets(digest,user_id,expires_at) VALUES (%s,%s,now()+interval '30 minutes')",
                       (digest(token), user["id"]))
        origin = os.environ.get("APP_ORIGIN", "http://localhost:3000")
        response = httpx.post("https://api.resend.com/emails", headers={
            "Authorization": "Bearer " + os.environ["RESEND_API_KEY"], "Content-Type": "application/json",
        }, json={"from": os.environ["EMAIL_FROM"], "to": [email], "subject": "Reset your Bergscope password",
                 "text": f"Reset your password within 30 minutes: {origin}/workspace#reset={token}\n"
                         "If you did not request this, ignore this email."}, timeout=10)
        response.raise_for_status()
    except (DatabaseError, httpx.HTTPError, KeyError):
        log.warning("Password reset delivery failed")


@api.post("/auth/password-reset/request", status_code=202)
def request_password_reset(request: Request, data: ResetRequest, tasks: BackgroundTasks):
    check_origin(request)
    rate("account:reset-ip", 10, 3600, request=request)
    rate("account:reset-email:" + digest(data.email), 3, 3600)
    if not (os.environ.get("RESEND_API_KEY") and os.environ.get("EMAIL_FROM")):
        raise HTTPException(503, "Password reset email is unavailable. Contact hello@bergscope.com.")
    tasks.add_task(deliver_password_reset, data.email)
    return {"accepted": True}


@api.post("/auth/password-reset/complete")
def complete_password_reset(request: Request, data: ResetComplete):
    check_origin(request)
    rate("account:reset-complete", 20, 600, request=request)
    with transaction() as tx:
        # Match the user-first lock order used when issuing reset links.
        user = tx.execute(
            """SELECT u.id FROM users u JOIN password_resets r ON r.user_id=u.id
               WHERE r.digest=%s AND r.expires_at>now() FOR UPDATE OF u""",
            (digest(data.token),),
        ).fetchone()
        if not user:
            raise HTTPException(400, "This reset link is invalid or expired. Request a new one.")
        row = tx.execute(
            "DELETE FROM password_resets WHERE digest=%s AND expires_at>now() RETURNING user_id",
            (digest(data.token),),
        ).fetchone()
        if not row:
            raise HTTPException(400, "This reset link is invalid or expired. Request a new one.")
        tx.execute("UPDATE users SET password_hash=%s WHERE id=%s", (PASSWORDS.hash(data.password), row["user_id"]))
        tx.execute("DELETE FROM sessions WHERE user_id=%s", (row["user_id"],))
        tx.execute("DELETE FROM password_resets WHERE user_id=%s", (row["user_id"],))
    return {"reset": True}


TERMS_VERSION = "2026-12-12"
PRIVACY_VERSION = "2026-12-12"


def auth_rate(request: Request):
    # Isolate authentication traffic by client so one busy network cannot
    # exhaust the sign-in allowance for every customer.
    rate("account:auth-ip", 120, request=request)


@api.post("/auth/signup")
def signup(request: Request, data: Signup):
    check_origin(request)
    auth_rate(request)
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
            if data.campaign_source:
                tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,%s)",
                           (workspace, "acquisition_" + data.campaign_source))
            session_cookie(response, tx, user_id)
    except UniqueViolation:
        raise HTTPException(409, "Unable to register this email") from None
    return response


@api.post("/auth/login")
def login(request: Request, data: Credentials):
    check_origin(request)
    auth_rate(request)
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
def github_start(request: Request, signup: bool = False, legal_acceptance: bool = False,
                 campaign_source: str | None = None):
    auth_rate(request)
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
        if campaign_source in CAMPAIGN_SOURCES:
            response.set_cookie("ledger_oauth_campaign", state + ":" + campaign_source, max_age=600,
                                secure=origin.startswith("https:"), httponly=True, samesite="lax")
    if not signup or not legal_acceptance or campaign_source not in CAMPAIGN_SOURCES:
        response.delete_cookie("ledger_oauth_campaign")
    return response


@api.get("/auth/github/callback")
def github_finish(request: Request, code: str, state: str):
    auth_rate(request)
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
                campaign = request.cookies.get("ledger_oauth_campaign", "")
                campaign_state, _, source = campaign.partition(":")
                if campaign_state == state and source in CAMPAIGN_SOURCES:
                    tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,%s)",
                               (workspace, "acquisition_" + source))
            response = RedirectResponse(origin + "/workspace", status_code=303)
            session_cookie(response, tx, identity)
    except UniqueViolation:
        raise HTTPException(409, "This email already uses password sign-in") from None
    response.delete_cookie("ledger_oauth_state")
    response.delete_cookie("ledger_oauth_verifier")
    response.delete_cookie("ledger_oauth_legal")
    response.delete_cookie("ledger_oauth_campaign")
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

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Workspace name must contain at least 2 characters")
        return value


class Membership(Model):
    email: str = Field(min_length=3, max_length=254)
    role: Literal["admin", "member"]

    @field_validator("email")
    @classmethod
    def clean_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email")
        return value


@api.post("/workspaces", status_code=201)
def create_workspace(data: Label, request: Request):
    check_origin(request)
    user = user_for(request)
    rate("workspace-create:" + str(user["id"]), 8, 3600)
    with transaction() as tx:
        identity = add_workspace(tx, user["id"], data.name)
        tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'workspace_created')", (identity,))
    return {"id": identity}


@api.put("/workspaces/{workspace}/profile")
def update_workspace_profile(workspace: UUID, data: Label, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "owner", allow_key=False)
    rate("workspace-profile:" + str(workspace), 20, 3600, request=request)
    with transaction() as tx:
        updated = tx.execute(
            "UPDATE workspaces SET name=%s WHERE id=%s RETURNING id, name",
            (data.name, workspace),
        ).fetchone()
    if not updated:
        raise HTTPException(404, "Workspace not found")
    return updated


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


@api.get("/workspaces/{workspace}/invitations")
def pending_invitations(workspace: UUID, request: Request):
    workspace_access(request, workspace, "owner", allow_key=False)
    with transaction() as tx:
        return tx.execute("""SELECT recipient,role,expires_at FROM invitations
                             WHERE workspace_id=%s AND expires_at>now() ORDER BY expires_at""",
                          (workspace,)).fetchall()


@api.delete("/workspaces/{workspace}/invitations")
def revoke_invitation(workspace: UUID, data: ResetRequest, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "owner", allow_key=False)
    with transaction() as tx:
        removed = tx.execute("DELETE FROM invitations WHERE workspace_id=%s AND recipient=%s",
                             (workspace, data.email)).rowcount
    return {"revoked": bool(removed)}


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
        return tx.execute("""SELECT id,label,created_at,expires_at,last_used_at,request_count,scopes FROM api_keys
                            WHERE workspace_id=%s ORDER BY created_at DESC""",
                          (workspace,)).fetchall()


class ApiKeyRequest(Model):
    name: str = Field(min_length=2, max_length=100)
    expires_in_days: int = Field(default=90, ge=1, le=365)
    scopes: list[Literal["scans:read", "scans:create", "bundles:read", "monitors:read", "alerts:read", "reviews:read"]] = Field(
        default_factory=lambda: ["scans:read"], min_length=1, max_length=6)

    @field_validator("scopes")
    @classmethod
    def unique_scopes(cls, values):
        if len(values) != len(set(values)):
            raise ValueError("API key permissions cannot contain duplicates")
        return values


@api.post("/workspaces/{workspace}/keys", status_code=201)
def create_key(workspace: UUID, data: ApiKeyRequest, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    user = user_for(request)
    token, identity = "il_" + secrets.token_urlsafe(32), uuid4()
    expires_at = datetime.now(UTC) + timedelta(days=data.expires_in_days)
    with transaction() as tx:
        tx.execute("""INSERT INTO api_keys(digest,workspace_id,created_by,id,label,expires_at,scopes)
                      VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                   (digest(token), workspace, user["id"], identity, data.name, expires_at, Jsonb(data.scopes)))
    return {"id": identity, "token": token, "expires_at": expires_at, "scopes": data.scopes}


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


class TrustPolicyRequest(Model):
    principal: str = Field(min_length=1, max_length=600)


@api.post("/workspaces/{workspace}/trust-policy")
def workspace_trust_policy(workspace: UUID, data: TrustPolicyRequest, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    rate("trust-policy:" + str(workspace), 60)
    try:
        return trust_policy(workspace, data.principal)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


@api.post("/workspaces/{workspace}/preflight")
def preflight(workspace: UUID, config: CaptureConfig, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    check_live_config(workspace, config)
    rate("preflight:" + str(workspace), 10)
    with transaction(workspace) as tx:
        bound_scope = tx.execute("SELECT bucket,prefix FROM workspace_plan_scopes WHERE workspace_id=%s",
                                 (workspace,)).fetchone()
        if bound_scope:
            try:
                enforce_design_partner_scope(tx, workspace, config.scope, bind_if_unset=False)
            except PlanScopeExceeded as error:
                raise HTTPException(402, str(error)) from None
    return connection_preflight(workspace, config)


def scan_request_key(request):
    value = request.headers.get("idempotency-key")
    if value is None:
        return None
    try:
        return UUID(value)
    except ValueError:
        raise HTTPException(400, "Idempotency-Key must be a UUID") from None


def is_official_sample_bundle(raw):
    """Only exact, server-generated sample archives qualify for free practice."""
    return raw in {demo_bundle(name) for name in DEMO_NAMES}


def enqueue(workspace, kind, raw, config, scope, request_key=None, *, billable=True):
    identity = uuid4()
    request_hash = hashlib.sha256(
        kind.encode() + b"\0" + (raw or b"") + b"\0" + json.dumps(config, sort_keys=True).encode()
    ).hexdigest()
    with transaction(workspace) as tx:
        if request_key:
            tx.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (workspace,))
            previous = tx.execute(
                "SELECT request_hash,run_id FROM scan_requests WHERE workspace_id=%s AND request_key=%s",
                (workspace, request_key),
            ).fetchone()
            if previous:
                if previous["request_hash"] != request_hash:
                    raise HTTPException(409, "This request key was already used for different scan inputs")
                return {"id": previous["run_id"], "status": "accepted"}
        if billable and not charge_run(tx, workspace):
            raise HTTPException(402, "Monthly scan allowance reached. Review billing.")
        if not billable:
            tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'run_requested')", (workspace,))
        if billable:
            try:
                enforce_design_partner_scope(tx, workspace, scope)
            except PlanScopeExceeded as error:
                raise HTTPException(402, str(error)) from None
        tx.execute("""INSERT INTO runs(workspace_id,id,kind,status,bundle,config)
                      VALUES (%s,%s,%s,'queued',%s,%s)""", (workspace, identity, kind, raw, Jsonb(config)))
        if request_key:
            tx.execute("""INSERT INTO scan_requests(workspace_id,request_key,request_hash,run_id)
                          VALUES (%s,%s,%s,%s)""", (workspace, request_key, request_hash, identity))
    try:
        run_scan.apply_async(args=[str(workspace), str(identity)], retry=False)
    except (BrokerError, redis.RedisError, OSError):
        log.warning("Scan queued in database and awaiting dispatcher recovery")
    return {"id": identity, "status": "queued"}


@api.post("/workspaces/{workspace}/scans/bundle", status_code=202)
async def upload(workspace: UUID, request: Request):
    check_origin(request)
    await asyncio.to_thread(workspace_access, request, workspace, api_scope="scans:create")
    await asyncio.to_thread(rate, "runs:" + str(workspace), 20)
    options_header = request.headers.get("x-bergscope-analysis-options")
    if options_header is not None and len(options_header) > 8192:
        raise HTTPException(422, "Analysis options exceed the header size limit")
    try:
        options = AnalysisOptions.model_validate_json(options_header).model_dump(mode="json") if options_header is not None else {}
    except ValueError:
        raise HTTPException(422, "Invalid analysis options") from None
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
    synthetic_sample = is_official_sample_bundle(raw)
    result = await asyncio.to_thread(
        enqueue, workspace, "offline", raw, options, bundle.inventory.scope, scan_request_key(request),
        billable=not synthetic_sample,
    )
    result["synthetic_sample"] = synthetic_sample
    return result


def check_live_config(workspace, config):
    if config.connection == "minio":
        allowed = os.environ.get("CUSTOMER_MINIO_SCOPE")
        current = f"{workspace}:{config.scope.bucket}/{config.scope.prefix}"
        if not allowed or current != allowed:
            raise HTTPException(403, "MinIO access requires an operator-assigned workspace and prefix")
    if config.connection == "aws" and not config.role_arn:
        raise HTTPException(422, "AWS scanning requires a read-only role ARN")


def require_live_connection(workspace, config):
    """Reject broken live sources before consuming scan allowance or saving monitors."""
    with transaction(workspace) as tx:
        bound_scope = tx.execute(
            "SELECT bucket,prefix FROM workspace_plan_scopes WHERE workspace_id=%s", (workspace,),
        ).fetchone()
        if bound_scope:
            try:
                enforce_design_partner_scope(tx, workspace, config.scope, bind_if_unset=False)
            except PlanScopeExceeded as error:
                raise HTTPException(402, str(error)) from None

    result = connection_preflight(workspace, config)
    if not result["ok"]:
        failures = [check for check in result["checks"] if check["status"] == "fail"]
        raise HTTPException(422, detail={
            "message": "Read-only connection checks failed. Resolve these issues before starting a live scan or monitor.",
            "checks": failures,
        })


@api.post("/workspaces/{workspace}/scans/live", status_code=202)
def live_scan(workspace: UUID, config: CaptureConfig, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    check_live_config(workspace, config)
    rate("runs:" + str(workspace), 20)
    require_live_connection(workspace, config)
    return enqueue(workspace, "live", None, config.model_dump(mode="json"), config.scope, scan_request_key(request))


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
def scans(workspace: UUID, request: Request, offset: int = Query(default=0, ge=0, le=1000000),
          search: str = Query(default="", max_length=100),
          status: Literal["all", "queued", "running", "completed", "failed"] = "all"):
    workspace_access(request, workspace, api_scope="scans:read")
    with transaction(workspace) as tx:
        return tx.execute("""SELECT id,kind,status,error,created_at,changed_at,retry_count,retry_after,
                                    report->>'fingerprint' AS fingerprint,
                                    report->'payload'->>'source' AS source,
                                    report->'payload'->>'capturedAt' AS captured_at,
                                    report->'payload'->'scope' AS scope,
                                    report->'payload'->'summary' AS summary
                             FROM runs WHERE workspace_id=%s
                               AND (%s='all' OR status=%s)
                               AND (%s='' OR position(lower(%s) in lower(id::text)) > 0
                                 OR position(lower(%s) in lower(coalesce(report->'payload'->'scope'->>'bucket',''))) > 0
                                 OR position(lower(%s) in lower(coalesce(report->'payload'->'scope'->>'prefix',''))) > 0)
                             ORDER BY created_at DESC,id DESC LIMIT 100 OFFSET %s""",
                          (workspace, status, status, search, search, search, search, offset)).fetchall()


@api.get("/workspaces/{workspace}/dashboard/summary")
def dashboard_summary(workspace: UUID, request: Request):
    """Aggregate retained runs and alert events independently of paginated lists."""
    workspace_access(request, workspace, allow_key=False)
    with transaction(workspace) as tx:
        counts = tx.execute(
            """SELECT count(*) FILTER (
                          WHERE report->'payload'->>'source' IS DISTINCT FROM 'Synthetic sandbox'
                      ) AS retained,
                      count(*) FILTER (
                          WHERE status='completed'
                            AND report->'payload'->>'source' IS DISTINCT FROM 'Synthetic sandbox'
                      ) AS completed,
                      count(*) FILTER (
                          WHERE status='failed'
                            AND report->'payload'->>'source' IS DISTINCT FROM 'Synthetic sandbox'
                      ) AS failed,
                      count(*) FILTER (
                          WHERE report->'payload'->>'source'='Synthetic sandbox'
                      ) AS practice_retained,
                      count(*) FILTER (
                          WHERE status='completed'
                            AND report->'payload'->>'source'='Synthetic sandbox'
                      ) AS practice_completed,
                      count(*) FILTER (
                          WHERE status='failed'
                            AND report->'payload'->>'source'='Synthetic sandbox'
                      ) AS practice_failed
               FROM runs WHERE workspace_id=%s""", (workspace,)
        ).fetchone()
        incidents = tx.execute(
            """SELECT count(*) FILTER (WHERE status IN ('open','acknowledged')) AS active,
                      count(*) FILTER (WHERE status='open') AS unacknowledged
               FROM alert_incidents WHERE workspace_id=%s""", (workspace,)
        ).fetchone()
        activity = tx.execute(
            """WITH calendar AS (
                   SELECT generate_series(current_date - 29, current_date, interval '1 day')::date AS day
               ), daily AS (
                   SELECT created_at::date AS day, count(*) AS alerts FROM alerts
                   WHERE workspace_id=%s AND created_at >= current_date - 29 GROUP BY created_at::date
               )
               SELECT calendar.day, coalesce(daily.alerts, 0) AS alerts
               FROM calendar LEFT JOIN daily USING (day) ORDER BY calendar.day""", (workspace,)
        ).fetchall()
        latest_customer = tx.execute(
            """SELECT id,kind,status,created_at,changed_at,
                      report->>'fingerprint' AS fingerprint,
                      report->'payload'->>'source' AS source,
                      report->'payload'->>'capturedAt' AS captured_at,
                      report->'payload'->'scope' AS scope,
                      report->'payload'->'summary' AS summary
               FROM runs WHERE workspace_id=%s AND status='completed'
                 AND report IS NOT NULL AND report->'payload'->>'source' IS DISTINCT FROM 'Synthetic sandbox'
               ORDER BY created_at DESC,id DESC LIMIT 1""", (workspace,)
        ).fetchone()
        return {"runs": counts, "incidents": incidents, "alertActivity": activity,
                "latestCustomerRun": latest_customer}


@api.get("/workspaces/{workspace}/scans/activity")
def scan_activity(workspace: UUID, request: Request, days: int = Query(default=90, ge=7, le=90)):
    """Return a bounded daily run count for the workspace dashboard chart."""
    workspace_access(request, workspace, api_scope="scans:read")
    with transaction(workspace) as tx:
        return tx.execute(
            """WITH calendar AS (
                   SELECT generate_series(current_date - (%s::int - 1), current_date, interval '1 day')::date AS day
               ), daily AS (
                   SELECT created_at::date AS day, count(*) AS runs
                   FROM run_usage
                   WHERE workspace_id=%s AND created_at >= current_date - (%s::int - 1)
                   GROUP BY created_at::date
               )
               SELECT calendar.day, coalesce(daily.runs, 0) AS runs
               FROM calendar LEFT JOIN daily USING (day)
               ORDER BY calendar.day""",
            (days, workspace, days),
        ).fetchall()


@api.get("/workspaces/{workspace}/scans/{identity}")
def read_scan(workspace: UUID, identity: UUID, request: Request):
    workspace_access(request, workspace, api_scope="scans:read")
    row = get_run(workspace, identity, "report")
    if not row:
        raise HTTPException(404, "Scan not found")
    return row


@api.post("/workspaces/{workspace}/scans/{identity}/retry", status_code=202)
def retry_scan(workspace: UUID, identity: UUID, request: Request):
    """Create a new manual run from a failed run's retained inputs."""
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    rate("runs:" + str(workspace), 20)
    with transaction(workspace) as tx:
        row = tx.execute(
            "SELECT kind,status,bundle,config FROM runs WHERE workspace_id=%s AND id=%s", (workspace, identity),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Scan not found")
    if row["status"] != "failed":
        raise HTTPException(409, "Only failed runs can be retried")
    if row["kind"] == "offline":
        if not row["bundle"]:
            raise HTTPException(409, "The original bundle is unavailable. Upload it again.")
        raw = bytes(row["bundle"])
        scope = read_bundle(raw).inventory.scope
        return enqueue(workspace, "offline", raw, row["config"] or {}, scope, scan_request_key(request),
                       billable=not is_official_sample_bundle(raw))
    config = CaptureConfig.model_validate(row["config"])
    check_live_config(workspace, config)
    require_live_connection(workspace, config)
    # A manual retry is a new run, including when the source was a scheduled monitor.
    return enqueue(workspace, "live", None, config.model_dump(mode="json"), config.scope, scan_request_key(request))


@api.get("/workspaces/{workspace}/compare")
def compare_workspace_runs(workspace: UUID, request: Request, before: UUID, after: UUID,
                           offset: int = Query(default=0, ge=0, le=400000),
                           format: Literal["json", "summary", "csv", "proof-csv", "class-csv", "policy-csv", "lineage-csv"] = "json"):
    """Compare retained signed reports inside the caller's workspace."""
    workspace_access(request, workspace, api_scope="scans:read")
    if before == after:
        raise HTTPException(400, "Choose two different evidence runs")
    with transaction(workspace) as tx:
        rows = tx.execute(
            """SELECT id,status,report,created_at FROM runs
               WHERE workspace_id=%s AND id IN (%s,%s)""", (workspace, before, after)
        ).fetchall()
    by_id = {row["id"]: row for row in rows}
    if before not in by_id or after not in by_id:
        raise HTTPException(404, "Evidence run not found")
    left, right = by_id[before], by_id[after]
    if any(row["status"] != "completed" or not row["report"] for row in (left, right)):
        raise HTTPException(409, "Both evidence runs must be completed")
    if left["created_at"] > right["created_at"]:
        raise HTTPException(400, "Choose the earlier run as the baseline")
    try:
        if format == "summary":
            comparison = compare_reports(left["report"], right["report"], trusted_keys(), summary_only=True)
            return {key: comparison[key] for key in ("before", "after", "delta", "costComparison", "note")}
        if format in {"csv", "proof-csv", "class-csv", "policy-csv", "lineage-csv"}:
            comparison = compare_reports(left["report"], right["report"], trusted_keys(),
                                        limit=len(left["report"]["payload"].get("findings", []))
                                        + len(right["report"]["payload"].get("findings", []))
                                        + len(left["report"]["payload"].get("proof", []))
                                        + len(right["report"]["payload"].get("proof", []))
                                        + len(left["report"]["payload"].get("lineage", []))
                                        + len(right["report"]["payload"].get("lineage", [])))
            if format == "lineage-csv":
                if comparison["lineageChanges"]["status"] != "available":
                    raise HTTPException(409, "Lineage was not recorded in both captures")
                return Response(lineage_comparison_csv(comparison), media_type="text/csv",
                                headers={"Content-Disposition": 'attachment; filename="bergscope-lineage-changes.csv"',
                                         "Cache-Control": "no-store"})
            if format == "policy-csv":
                return Response(policy_comparison_csv(comparison), media_type="text/csv",
                                headers={"Content-Disposition": 'attachment; filename="bergscope-policy-changes.csv"',
                                         "Cache-Control": "no-store"})
            if format == "class-csv":
                return Response(class_comparison_csv(comparison), media_type="text/csv",
                                headers={"Content-Disposition": 'attachment; filename="bergscope-storage-classes.csv"',
                                         "Cache-Control": "no-store"})
            if format == "proof-csv":
                return Response(proof_comparison_csv(comparison), media_type="text/csv",
                                headers={"Content-Disposition": 'attachment; filename="bergscope-proof-comparison.csv"',
                                         "Cache-Control": "no-store"})
            return Response(comparison_csv(comparison), media_type="text/csv",
                            headers={"Content-Disposition": 'attachment; filename="bergscope-comparison.csv"',
                                     "Cache-Control": "no-store"})
        return compare_reports(left["report"], right["report"], trusted_keys(), offset=offset)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@api.delete("/workspaces/{workspace}/scans/{identity}")
def delete_scan(workspace: UUID, identity: UUID, request: Request):
    """Let workspace admins permanently remove a terminal run and its stored inputs."""
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    rate("scan-delete:" + str(workspace), 30)
    with transaction(workspace) as tx:
        run = tx.execute(
            """SELECT status,report->>'fingerprint' AS fingerprint
               FROM runs WHERE workspace_id=%s AND id=%s FOR UPDATE""",
            (workspace, identity),
        ).fetchone()
        if not run:
            raise HTTPException(404, "Evidence run not found")
        if run["status"] in {"queued", "running"}:
            raise HTTPException(409, "Wait for the evidence run to finish before deleting it")
        linked = tx.execute(
            """SELECT EXISTS(SELECT 1 FROM alert_incidents i
                 JOIN alert_incident_events e ON e.workspace_id=i.workspace_id AND e.incident_id=i.id
                 WHERE i.workspace_id=%s AND i.latest_run_id=%s AND e.run_id<>%s) AS protected""",
            (workspace, identity, identity),
        ).fetchone()
        if linked and linked["protected"]:
            raise HTTPException(409, "This run anchors an incident with other evidence. Retain it until the linked "
                                     "incident history can be preserved.")
        receipt = False
        if run["fingerprint"]:
            receipt_row = tx.execute(
                "SELECT EXISTS(SELECT 1 FROM receipts WHERE fingerprint=%s) AS registered",
                (run["fingerprint"],),
            ).fetchone()
            receipt = bool(receipt_row and receipt_row["registered"])
        tx.execute("DELETE FROM runs WHERE workspace_id=%s AND id=%s", (workspace, identity))
    return {"deleted": True, "public_receipt_remains": receipt}


@api.get("/workspaces/{workspace}/scans/{identity}/deletion-impact")
def scan_deletion_impact(workspace: UUID, identity: UUID, request: Request):
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        row = tx.execute(
            """SELECT r.status,r.report->>'fingerprint' AS fingerprint,
                      EXISTS(SELECT 1 FROM receipts p WHERE p.fingerprint=r.report->>'fingerprint') AS public_receipt,
                      EXISTS(SELECT 1 FROM review_cases c WHERE c.workspace_id=r.workspace_id AND c.run_id=r.id) AS review,
                      (SELECT count(*) FROM alerts a WHERE a.workspace_id=r.workspace_id AND a.run_id=r.id) AS alerts,
                      (SELECT count(*) FROM alert_incidents i WHERE i.workspace_id=r.workspace_id
                         AND i.latest_run_id=r.id) AS incidents,
                      (r.monitor_id IS NOT NULL) AS monitor_run,
                      EXISTS(SELECT 1 FROM alert_incidents i
                        JOIN alert_incident_events e ON e.workspace_id=i.workspace_id AND e.incident_id=i.id
                        WHERE i.workspace_id=r.workspace_id AND i.latest_run_id=r.id
                          AND e.run_id<>r.id) AS protected
               FROM runs r WHERE r.workspace_id=%s AND r.id=%s""", (workspace, identity),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Evidence run not found")
    return {"deletable": row["status"] not in {"queued", "running"} and not row["protected"],
            "protected_incident_history": row["protected"], "public_receipt": row["public_receipt"],
            "review": row["review"], "alerts": row["alerts"], "incidents": row["incidents"],
            "monitor_run": row["monitor_run"]}


@api.get("/workspaces/{workspace}/scans/{identity}/stream")
async def stream_scan(workspace: UUID, identity: UUID, request: Request):
    await asyncio.to_thread(workspace_access, request, workspace, api_scope="scans:read")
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
def export_scan(workspace: UUID, identity: UUID, kind: str, request: Request, path: str | None = None):
    workspace_access(request, workspace, api_scope="bundles:read" if kind == "bundle" else "scans:read")
    if kind == "bundle":
        row = get_run(workspace, identity, "bundle")
        if not row or row["status"] != "completed":
            raise HTTPException(404, "Completed source bundle not found")
        return Response(bytes(row["bundle"]), media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="source-bundle.zip"'})
    row = get_run(workspace, identity, "report")
    if not row or not row["report"]:
        raise HTTPException(404, "Completed report not found")
    return public_download(row["report"], kind, path)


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
    storage_alert_min_bytes: int = Field(default=0, ge=0, le=9007199254740991)
    config: CaptureConfig


class MonitorSchedule(Model):
    name: str = Field(min_length=2, max_length=100)
    schedule_hours: int = Field(ge=1, le=168)


class MonitorAlertThreshold(Model):
    storage_alert_min_bytes: int = Field(ge=0, le=9007199254740991)


@api.put("/workspaces/{workspace}/monitors/{identity}/alert-threshold")
def update_monitor_alert_threshold(workspace: UUID, identity: UUID, data: MonitorAlertThreshold, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        row = tx.execute("""UPDATE monitors SET storage_alert_min_bytes=%s
                            WHERE workspace_id=%s AND id=%s RETURNING id""",
                         (data.storage_alert_min_bytes, workspace, identity)).fetchone()
    if not row:
        raise HTTPException(404, "Monitor not found")
    return {"updated": True}


@api.get("/workspaces/{workspace}/monitors/{identity}/config")
def monitor_config(workspace: UUID, identity: UUID, request: Request):
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        row = tx.execute("SELECT config FROM monitors WHERE workspace_id=%s AND id=%s",
                         (workspace, identity)).fetchone()
    if not row:
        raise HTTPException(404, "Monitor not found")
    return row["config"]


@api.put("/workspaces/{workspace}/monitors/{identity}/config")
def update_monitor_config(workspace: UUID, identity: UUID, data: CaptureConfig, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        row = tx.execute("SELECT config FROM monitors WHERE workspace_id=%s AND id=%s",
                         (workspace, identity)).fetchone()
    if not row:
        raise HTTPException(404, "Monitor not found")
    if row["config"]["scope"] != data.scope.model_dump():
        raise HTTPException(409, "Create a new monitor for a different scope to preserve evidence history")
    check_live_config(workspace, data)
    require_live_connection(workspace, data)
    with transaction(workspace) as tx:
        locked = tx.execute("SELECT id FROM monitors WHERE workspace_id=%s AND id=%s FOR UPDATE",
                            (workspace, identity)).fetchone()
        if not locked:
            raise HTTPException(404, "Monitor not found")
        active = tx.execute("""SELECT 1 FROM runs WHERE workspace_id=%s AND monitor_id=%s
                               AND status IN ('queued','running') LIMIT 1""", (workspace, identity)).fetchone()
        if active:
            raise HTTPException(409, "Wait for the active monitor run to finish before changing its configuration")
        updated = tx.execute("""UPDATE monitors SET config=%s, last_policy=NULL
                                WHERE workspace_id=%s AND id=%s AND config=%s RETURNING id""",
                             (Jsonb(data.model_dump(mode="json")), workspace, identity, Jsonb(row["config"]))).fetchone()
        if not updated:
            raise HTTPException(409, "Monitor configuration changed. Reload and try again.")
    return {"updated": True}


class AlertNotificationPreference(Model):
    email_alerts: bool


@api.get("/workspaces/{workspace}/notification-preferences")
def notification_preferences(workspace: UUID, request: Request):
    workspace_access(request, workspace, "member", allow_key=False)
    actor = user_for(request)
    with transaction(workspace) as tx:
        row = tx.execute(
            "SELECT email_alerts FROM notification_preferences WHERE workspace_id=%s AND user_id=%s",
            (workspace, actor["id"]),
        ).fetchone()
    return {
        "email_alerts": bool(row and row["email_alerts"]),
        "email_configured": bool(os.environ.get("RESEND_API_KEY") and os.environ.get("EMAIL_FROM")),
    }


@api.put("/workspaces/{workspace}/notification-preferences")
def update_notification_preferences(workspace: UUID, data: AlertNotificationPreference, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "member", allow_key=False)
    if data.email_alerts and not (os.environ.get("RESEND_API_KEY") and os.environ.get("EMAIL_FROM")):
        raise HTTPException(503, "Email notifications are not configured for this service yet")
    actor = user_for(request)
    with transaction(workspace) as tx:
        tx.execute(
            """INSERT INTO notification_preferences(workspace_id,user_id,email_alerts)
               VALUES (%s,%s,%s)
               ON CONFLICT(workspace_id,user_id) DO UPDATE
               SET email_alerts=excluded.email_alerts,updated_at=now()""",
            (workspace, actor["id"], data.email_alerts),
        )
        if not data.email_alerts:
            tx.execute(
                """UPDATE alert_deliveries SET status='cancelled',claimed_at=NULL,
                          last_error='Member disabled email alerts'
                   WHERE workspace_id=%s AND user_id=%s AND status IN ('pending','sending','failed')""",
                (workspace, actor["id"]),
            )
    return {"email_alerts": data.email_alerts}


@api.get("/workspaces/{workspace}/alert-deliveries")
def alert_deliveries(workspace: UUID, request: Request, offset: int = Query(default=0, ge=0, le=1000000)):
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        return tx.execute(
            """SELECT d.id,d.kind,d.status,d.attempt_count,d.next_attempt_at,d.sent_at,
                      d.last_error,d.created_at
               FROM alert_deliveries d
               WHERE d.workspace_id=%s
               ORDER BY d.created_at DESC,d.id DESC LIMIT 50 OFFSET %s""",
            (workspace, offset),
        ).fetchall()


@api.post("/workspaces/{workspace}/alert-deliveries/{identity}/retry")
def retry_alert_delivery(workspace: UUID, identity: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        row = tx.execute(
            """UPDATE alert_deliveries d
               SET status='pending',attempt_count=0,next_attempt_at=now(),claimed_at=NULL,last_error=NULL
               WHERE d.workspace_id=%s AND d.id=%s AND d.status='failed'
                 AND EXISTS (SELECT 1 FROM notification_preferences p
                             WHERE p.workspace_id=d.workspace_id AND p.user_id=d.user_id AND p.email_alerts)
               RETURNING d.id""",
            (workspace, identity),
        ).fetchone()
    if not row:
        raise HTTPException(409, "Delivery cannot be retried; check its status and notification preference")
    return {"queued": True}


@api.get("/workspaces/{workspace}/monitors")
def monitors(workspace: UUID, request: Request):
    workspace_access(request, workspace, api_scope="monitors:read")
    with transaction(workspace) as tx:
        return tx.execute("""SELECT m.id,m.name,m.schedule_hours,m.next_run,m.enabled,m.storage_alert_min_bytes,
                                    latest.status AS last_run_status,
                                    latest.changed_at AS last_run_at,
                                    latest.error AS last_run_error,
                                    run_times.last_success_at,
                                    run_times.last_failure_at,
                                    CASE WHEN b.plan='design_partner' AND
                                              (b.status IN ('active','trialing','on_trial','trial')
                                               OR (b.status='past_due' AND b.past_due_ends_at > now()))
                                         AND s.workspace_id IS NULL THEN 'needs_confirmation'
                                         WHEN b.plan='design_partner' AND
                                              (b.status IN ('active','trialing','on_trial','trial')
                                               OR (b.status='past_due' AND b.past_due_ends_at > now()))
                                         AND (m.config->'scope'->>'bucket' <> s.bucket
                                              OR m.config->'scope'->>'prefix' <> s.prefix)
                                         THEN 'outside_scope' ELSE 'allowed' END AS scope_state
                             FROM monitors m
                             LEFT JOIN billing_accounts b ON b.workspace_id=m.workspace_id
                             LEFT JOIN workspace_plan_scopes s ON s.workspace_id=m.workspace_id
                             LEFT JOIN LATERAL (
                                 SELECT r.status,r.changed_at,r.error FROM runs r
                                 WHERE r.workspace_id=m.workspace_id AND r.monitor_id=m.id AND r.kind='monitor'
                                 ORDER BY r.created_at DESC LIMIT 1
                             ) latest ON TRUE
                             LEFT JOIN LATERAL (
                                 SELECT max(r.changed_at) FILTER (WHERE r.status='completed') AS last_success_at,
                                        max(r.changed_at) FILTER (WHERE r.status='failed') AS last_failure_at
                                 FROM runs r
                                 WHERE r.workspace_id=m.workspace_id AND r.monitor_id=m.id AND r.kind='monitor'
                             ) run_times ON TRUE
                             WHERE m.workspace_id=%s ORDER BY m.next_run""", (workspace,)).fetchall()


@api.post("/workspaces/{workspace}/monitors", status_code=201)
def monitor(workspace: UUID, data: Monitor, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    check_live_config(workspace, data.config)
    require_live_connection(workspace, data.config)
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
        tx.execute("""INSERT INTO monitors(workspace_id,id,name,config,schedule_hours,storage_alert_min_bytes)
                      VALUES (%s,%s,%s,%s,%s,%s)""",
                   (workspace, identity, data.name, Jsonb(data.config.model_dump(mode="json")), data.schedule_hours,
                    data.storage_alert_min_bytes))
        tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'monitor_created')", (workspace,))
    return {"id": identity}


@api.delete("/workspaces/{workspace}/monitors/{identity}")
def disable_monitor(workspace: UUID, identity: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        tx.execute("UPDATE monitors SET enabled=false WHERE workspace_id=%s AND id=%s", (workspace, identity))
    return {"disabled": True}


@api.put("/workspaces/{workspace}/monitors/{identity}/schedule")
def update_monitor_schedule(workspace: UUID, identity: UUID, data: MonitorSchedule, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        updated = tx.execute(
            """UPDATE monitors SET name=%s,
               next_run=CASE WHEN schedule_hours<>%s THEN now() + (%s * interval '1 hour') ELSE next_run END,
               schedule_hours=%s WHERE workspace_id=%s AND id=%s RETURNING id""",
            (data.name, data.schedule_hours, data.schedule_hours, data.schedule_hours, workspace, identity),
        ).fetchone()
        if not updated:
            raise HTTPException(404, "Monitor not found")
    return {"updated": True}


@api.post("/workspaces/{workspace}/monitors/{identity}/resume")
def resume_monitor(workspace: UUID, identity: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        row = tx.execute("SELECT config,enabled FROM monitors WHERE workspace_id=%s AND id=%s",
                         (workspace, identity)).fetchone()
    if not row:
        raise HTTPException(404, "Monitor not found")
    if row["enabled"]:
        return {"enabled": True}
    config = CaptureConfig.model_validate(row["config"])
    check_live_config(workspace, config)
    require_live_connection(workspace, config)
    with transaction(workspace) as tx:
        tx.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (workspace,))
        current = tx.execute("SELECT enabled FROM monitors WHERE workspace_id=%s AND id=%s FOR UPDATE",
                             (workspace, identity)).fetchone()
        if not current:
            raise HTTPException(404, "Monitor not found")
        if current["enabled"]:
            return {"enabled": True}
        try:
            enforce_design_partner_scope(tx, workspace, config.scope, bind_if_unset=False)
        except PlanScopeExceeded as error:
            raise HTTPException(402, str(error)) from None
        count = tx.execute("SELECT count(*) AS n FROM monitors WHERE workspace_id=%s AND enabled",
                           (workspace,)).fetchone()["n"]
        if count >= monitor_limit(tx, workspace):
            raise HTTPException(402, "Monitor limit reached")
        tx.execute("UPDATE monitors SET enabled=true,next_run=now() WHERE workspace_id=%s AND id=%s",
                   (workspace, identity))
    return {"enabled": True}


@api.get("/workspaces/{workspace}/monitors/{identity}/history")
def monitor_history(workspace: UUID, identity: UUID, request: Request,
                    offset: int = Query(default=0, ge=0, le=1000000)):
    """Return bounded, tenant-scoped snapshots for a scheduled monitor."""
    def valid_table_ids(tables):
        return isinstance(tables, dict) and bool(tables) and all(isinstance(v, str) and v for v in tables.values())

    workspace_access(request, workspace, api_scope="monitors:read")
    drift_rows = []
    with transaction(workspace) as tx:
        rows = tx.execute(
            """SELECT r.id, r.status, r.created_at, r.changed_at,
                      r.report->>'fingerprint' AS fingerprint,
                      r.report->'payload'->'summary' AS summary,
                      r.report->'payload'->'coverageIssues' AS coverage_issues,
                      r.report->'payload'->>'verdict' AS verdict,
                      r.report->'payload'->'scope' AS _scope,
                      r.report->'payload'->'selection' AS _selection,
                      r.report->'payload'->>'source' AS _source,
                      r.report->'payload'->>'selector' AS _selector,
                      r.report->'payload'->>'engine' AS _engine,
                      r.report->'payload'->'options' AS _options,
                      (SELECT jsonb_object_agg(key, value->'tableUuid')
                       FROM jsonb_each(CASE WHEN jsonb_typeof(r.report->'payload'->'policy')='object'
                           THEN r.report->'payload'->'policy' ELSE '{}'::jsonb END)) AS _tables
               FROM runs r
               JOIN monitors m ON m.workspace_id=r.workspace_id AND m.id=r.monitor_id
               WHERE r.workspace_id=%s AND r.monitor_id=%s AND r.kind='monitor'
                 AND r.status='completed' AND r.report IS NOT NULL
               ORDER BY r.changed_at DESC,r.id DESC LIMIT 51 OFFSET %s""",
            (workspace, identity, offset),
        ).fetchall()
        if len(rows) > 1:
            current, previous = rows[:2]
            same_capture = all(current.get(key) == previous.get(key) for key in (
                "_scope", "_selection", "_source", "_selector", "_engine", "_options", "_tables", "coverage_issues",
            ))
            same_capture = same_capture and bool(current.get("_engine")) and valid_table_ids(current.get("_tables"))
            full_coverage = not current.get("coverage_issues") and not previous.get("coverage_issues")
            if same_capture and full_coverage:
                drift_rows = tx.execute(
                    """SELECT r.id,
                              CASE WHEN jsonb_typeof(r.report->'payload'->'findings')='array'
                                     AND jsonb_array_length(r.report->'payload'->'findings') <= 5000
                                   THEN r.report->'payload'->'findings' END AS findings,
                              CASE WHEN jsonb_typeof(r.report->'payload'->'findings')='array'
                                   THEN jsonb_array_length(r.report->'payload'->'findings') ELSE -1 END AS finding_count
                       FROM runs r
                       JOIN monitors m ON m.workspace_id=r.workspace_id AND m.id=r.monitor_id
                       WHERE r.workspace_id=%s AND r.monitor_id=%s AND r.id=ANY(%s)
                         AND r.kind='monitor' AND r.status='completed' AND r.report IS NOT NULL""",
                    (workspace, identity, [current["id"], previous["id"]]),
                ).fetchall()
    snapshots = [dict(row) for row in rows]

    def comparison_signature(row):
        return tuple(row.get(key) for key in (
            "_scope", "_selection", "_source", "_selector", "_engine", "_options", "_tables", "coverage_issues",
        ))

    def finding_identity(item):
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            return None
        version = item.get("version")
        return (item["path"], version) if isinstance(version, str) else None

    drift_by_id = {str(row["id"]): row for row in drift_rows}

    for index, snapshot in enumerate(snapshots):
        for key in ("_scope", "_selection", "_source", "_selector", "_engine", "_options", "_tables"):
            snapshot.pop(key, None)
        if index + 1 == len(snapshots):
            snapshot["comparison"] = {"status": "baseline"}
            continue
        previous = rows[index + 1]
        if snapshot.get("coverage_issues") or previous.get("coverage_issues"):
            snapshot["comparison"] = {"status": "not_comparable"}
            continue
        if (not rows[index].get("_engine") or not valid_table_ids(rows[index].get("_tables"))
                or comparison_signature(rows[index]) != comparison_signature(previous)):
            snapshot["comparison"] = {"status": "not_comparable"}
            continue
        current_summary = snapshot.get("summary") or {}
        previous_summary = previous.get("summary") or {}
        delta = {
            key: current_summary[key] - previous_summary[key]
            for key in ("wastedBytes", "objects", "versions", "reachable", "findings")
            if isinstance(current_summary.get(key), (int, float))
            and not isinstance(current_summary.get(key), bool)
            and isinstance(previous_summary.get(key), (int, float))
            and not isinstance(previous_summary.get(key), bool)
        }
        try:
            if not current_summary.get("unpricedBytes") and not previous_summary.get("unpricedBytes"):
                delta["monthlyUsd"] = format(
                    Decimal(str(current_summary["monthlyUsd"])) - Decimal(str(previous_summary["monthlyUsd"])),
                    ".8f",
                )
        except (KeyError, InvalidOperation, TypeError, ValueError):
            pass
        if index == 0 and len(rows) > 1:
            current_detail = drift_by_id.get(str(rows[0]["id"]))
            previous_detail = drift_by_id.get(str(rows[1]["id"]))
            if current_detail and previous_detail:
                if current_detail["finding_count"] < 0 or previous_detail["finding_count"] < 0:
                    delta["findingChanges"] = {"status": "unavailable"}
                elif current_detail["finding_count"] > 5000 or previous_detail["finding_count"] > 5000:
                    delta["findingChanges"] = {"status": "detail_limit"}
                else:
                    current_findings = {
                        identity: item for item in (current_detail.get("findings") or [])
                        if (identity := finding_identity(item)) is not None
                    }
                    previous_findings = {
                        identity: item for item in (previous_detail.get("findings") or [])
                        if (identity := finding_identity(item)) is not None
                    }
                    introduced = [current_findings[key] for key in current_findings.keys() - previous_findings.keys()]
                    no_longer_flagged = [previous_findings[key] for key in previous_findings.keys() - current_findings.keys()]
                    changed = [
                        {"before": previous_findings[key], "after": current_findings[key]}
                        for key in current_findings.keys() & previous_findings.keys()
                        if any(current_findings[key].get(field) != previous_findings[key].get(field)
                               for field in ("bytes", "latest", "storageClass", "category", "eligibleEstimate", "monthlyUsd"))
                    ]

                    def summary(item):
                        return {key: item.get(key) for key in (
                            "path", "version", "bytes", "latest", "storageClass", "category", "eligibleEstimate", "monthlyUsd",
                        )}

                    introduced.sort(key=lambda item: (item.get("path", ""), item.get("version", "")))
                    no_longer_flagged.sort(key=lambda item: (item.get("path", ""), item.get("version", "")))
                    changed.sort(key=lambda item: (item["after"].get("path", ""), item["after"].get("version", "")))
                    delta["findingChanges"] = {
                        "status": "available",
                        "introducedCount": len(introduced),
                        "noLongerFlaggedCount": len(no_longer_flagged),
                        "changedCount": len(changed),
                        "introduced": [summary(item) for item in introduced[:5]],
                        "noLongerFlagged": [summary(item) for item in no_longer_flagged[:5]],
                        "changed": [{"before": summary(item["before"]),
                                     "after": summary(item["after"])} for item in changed[:5]],
                    }
        snapshot["comparison"] = {"status": "comparable", "delta": delta}
    # The extra row supplies the baseline for the final visible snapshot.
    return snapshots[:50]


@api.get("/workspaces/{workspace}/monitors/{identity}/history/export")
def export_monitor_history(workspace: UUID, identity: UUID, request: Request,
                           offset: int = Query(default=0, ge=0, le=1000000)):
    """Issue a signed, bounded drift packet for a monitor's completed history."""
    snapshots = monitor_history(workspace, identity, request, offset)
    packet = {
        "schema": "bergscope.monitor-drift.v1",
        "workspaceId": str(workspace),
        "monitorId": str(identity),
        "offset": offset,
        "observations": jsonable_encoder(snapshots),
        "limitations": [
            "History contains up to 50 completed monitor runs at the requested offset.",
            "Comparisons are emitted only when capture settings and coverage match.",
            "A finding no longer flagged is not proof that an object was deleted or recovered.",
            "This packet records Bergscope's observations; it is not an instruction to delete data.",
        ],
    }
    return JSONResponse(
        sign(packet, key_from_env()),
        headers={
            "Content-Disposition": f'attachment; filename="bergscope-drift-{identity}.json"',
            "Cache-Control": "private, no-store",
        },
    )


@api.get("/workspaces/{workspace}/alerts")
def alerts(workspace: UUID, request: Request):
    workspace_access(request, workspace, api_scope="alerts:read")
    with transaction(workspace) as tx:
        return tx.execute("""SELECT a.run_id,a.kind,a.detail,a.created_at,a.acknowledged_at,
                                    a.acknowledged_by,u.email AS acknowledged_by_email
                             FROM alerts a LEFT JOIN users u ON u.id=a.acknowledged_by
                             WHERE a.workspace_id=%s
                             ORDER BY a.acknowledged_at NULLS FIRST,a.created_at DESC LIMIT 100""",
                          (workspace,)).fetchall()


@api.get("/workspaces/{workspace}/alert-incidents")
def alert_incidents(workspace: UUID, request: Request, offset: int = Query(default=0, ge=0, le=1000000)):
    workspace_access(request, workspace, api_scope="alerts:read")
    with transaction(workspace) as tx:
        return tx.execute(
            """SELECT i.id,i.monitor_id,i.kind,i.status,i.first_seen_at,i.last_seen_at,i.resolved_at,
                      i.occurrence_count,i.latest_run_id,i.acknowledged_at,i.assigned_to,i.assigned_at,
                      assignee.email AS assigned_to_email,
                      actor.email AS acknowledged_by_email,a.detail
               FROM alert_incidents i
               LEFT JOIN users actor ON actor.id=i.acknowledged_by
               LEFT JOIN users assignee ON assignee.id=i.assigned_to
               LEFT JOIN alerts a ON a.workspace_id=i.workspace_id AND a.run_id=i.latest_run_id AND a.kind=i.kind
               WHERE i.workspace_id=%s
               ORDER BY CASE WHEN i.status IN ('open','acknowledged') THEN 0 ELSE 1 END,
                        i.last_seen_at DESC,i.id DESC LIMIT 100 OFFSET %s""",
            (workspace, offset),
        ).fetchall()


class IncidentAssignment(Model):
    assignee: UUID | None = None


@api.get("/workspaces/{workspace}/alert-incidents/{identity}/assignments")
def incident_assignments(workspace: UUID, identity: UUID, request: Request):
    workspace_access(request, workspace, api_scope="alerts:read")
    with transaction(workspace) as tx:
        return tx.execute(
            """SELECT a.created_at,actor.email AS actor_email,assignee.email AS assignee_email
               FROM incident_assignments a LEFT JOIN users actor ON actor.id=a.actor_id
               LEFT JOIN users assignee ON assignee.id=a.assignee_id
               WHERE a.workspace_id=%s AND a.incident_id=%s ORDER BY a.created_at DESC,a.id DESC LIMIT 100""",
            (workspace, identity),
        ).fetchall()


@api.get("/workspaces/{workspace}/alert-incidents/{identity}/events")
def incident_events(workspace: UUID, identity: UUID, request: Request,
                    offset: int = Query(default=0, ge=0, le=1000000)):
    """List source observations for one incident without exposing other workspaces."""
    workspace_access(request, workspace, api_scope="alerts:read")
    with transaction(workspace) as tx:
        incident = tx.execute("SELECT id FROM alert_incidents WHERE workspace_id=%s AND id=%s",
                              (workspace, identity)).fetchone()
        if not incident:
            raise HTTPException(404, "Alert incident not found")
        return tx.execute(
            """SELECT e.run_id,e.kind,e.created_at,r.report->>'fingerprint' AS fingerprint
               FROM alert_incident_events e
               JOIN runs r ON r.workspace_id=e.workspace_id AND r.id=e.run_id
               WHERE e.workspace_id=%s AND e.incident_id=%s
               ORDER BY e.created_at DESC,e.run_id DESC LIMIT 51 OFFSET %s""",
            (workspace, identity, offset),
        ).fetchall()


@api.post("/workspaces/{workspace}/alert-incidents/{identity}/assignment")
def assign_incident(workspace: UUID, identity: UUID, data: IncidentAssignment, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    actor = user_for(request)
    with transaction(workspace) as tx:
        incident = tx.execute(
            "SELECT status FROM alert_incidents WHERE workspace_id=%s AND id=%s FOR UPDATE", (workspace, identity),
        ).fetchone()
        if not incident:
            raise HTTPException(404, "Alert incident not found")
        if incident["status"] == "resolved":
            raise HTTPException(409, "Resolved incidents cannot be assigned")
        if data.assignee and not tx.execute(
            "SELECT 1 FROM memberships WHERE workspace_id=%s AND user_id=%s", (workspace, data.assignee),
        ).fetchone():
            raise HTTPException(422, "Assignee must be a member of this workspace")
        tx.execute(
            "UPDATE alert_incidents SET assigned_to=%s,assigned_at=now() WHERE workspace_id=%s AND id=%s",
            (data.assignee, workspace, identity),
        )
        tx.execute(
            "INSERT INTO incident_assignments(id,workspace_id,incident_id,actor_id,assignee_id) VALUES (%s,%s,%s,%s,%s)",
            (uuid4(), workspace, identity, actor["id"], data.assignee),
        )
    return {"assigned": True, "assignee": data.assignee}


@api.post("/workspaces/{workspace}/alert-incidents/{identity}/acknowledge")
def acknowledge_alert_incident(workspace: UUID, identity: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, "admin", allow_key=False)
    actor = user_for(request)
    with transaction(workspace) as tx:
        row = tx.execute(
            """UPDATE alert_incidents SET status='acknowledged',acknowledged_at=now(),acknowledged_by=%s
               WHERE workspace_id=%s AND id=%s AND status='open'
               RETURNING acknowledged_at,acknowledged_by""",
            (actor["id"], workspace, identity),
        ).fetchone()
        if row:
            return {"acknowledged": True, **row}
        existing = tx.execute(
            """SELECT status,acknowledged_at,acknowledged_by FROM alert_incidents
               WHERE workspace_id=%s AND id=%s""",
            (workspace, identity),
        ).fetchone()
        if not existing:
            raise HTTPException(404, "Alert incident not found")
        if existing["status"] == "resolved":
            raise HTTPException(409, "Resolved incidents cannot be acknowledged")
        return {"acknowledged": True, **existing}


@api.post("/workspaces/{workspace}/alerts/{run_id}/{kind}/acknowledge")
def acknowledge_alert(workspace: UUID, run_id: UUID, kind: str, request: Request):
    check_origin(request)
    if kind not in {"coverage", "policy_drift", "storage_leak", "missing_referenced_object",
                    "deletion_retained", "scan_failed", "plan_limit"}:
        raise HTTPException(404, "Alert not found")
    workspace_access(request, workspace, "admin", allow_key=False)
    actor = user_for(request)
    with transaction(workspace) as tx:
        row = tx.execute(
            """UPDATE alerts SET acknowledged_at=now(),acknowledged_by=%s
               WHERE workspace_id=%s AND run_id=%s AND kind=%s AND acknowledged_at IS NULL
               RETURNING acknowledged_at,acknowledged_by""",
            (actor["id"], workspace, run_id, kind),
        ).fetchone()
        if row:
            tx.execute(
                """UPDATE alert_incidents i SET status='acknowledged',acknowledged_at=COALESCE(i.acknowledged_at,now()),
                          acknowledged_by=COALESCE(i.acknowledged_by,%s)
                   WHERE i.workspace_id=%s AND EXISTS (
                     SELECT 1 FROM alert_incident_events e
                     WHERE e.workspace_id=i.workspace_id AND e.incident_id=i.id AND e.run_id=%s AND e.kind=%s
                   ) AND i.status='open'""",
                (actor["id"], workspace, run_id, kind),
            )
            return {"acknowledged": True, **row}
        existing = tx.execute(
            """SELECT acknowledged_at,acknowledged_by FROM alerts
               WHERE workspace_id=%s AND run_id=%s AND kind=%s""",
            (workspace, run_id, kind),
        ).fetchone()
        if not existing:
            raise HTTPException(404, "Alert not found")
        return {"acknowledged": True, **existing}


class ReviewAction(Model):
    action: Literal["open", "assign", "approve", "reject", "request_evidence", "reopen"]
    assigned_to: UUID | None = None
    note: str = Field(default="", max_length=2000)
    expected_updated_at: AwareDatetime | None = None


@api.get("/workspaces/{workspace}/review-queue")
def review_queue(workspace: UUID, request: Request, mine: bool = True, unassigned: bool = False,
                 status: Literal["pending_work", "pending", "more_evidence", "approved", "rejected", "all"] = "pending_work",
                 inactive_hours: int = Query(default=0, ge=0, le=8760),
                 offset: int = Query(default=0, ge=0, le=1000000)):
    """List actionable review cases without requiring a reviewer to find each report manually."""
    workspace_access(request, workspace, allow_key=False)
    if mine and unassigned:
        raise HTTPException(422, "Choose either assigned to me or unassigned.")
    actor = user_for(request)
    with transaction(workspace) as tx:
        return tx.execute(
            """SELECT c.id,c.run_id,c.status,c.report_fingerprint,c.assigned_to,c.updated_at,
                      u.email AS assigned_to_email
               FROM review_cases c LEFT JOIN users u ON u.id=c.assigned_to
               WHERE c.workspace_id=%s AND (%s='all' OR (%s='pending_work' AND c.status IN ('pending','more_evidence'))
                   OR c.status=%s)
                 AND (%s=false OR c.assigned_to=%s)
                 AND (%s=false OR c.assigned_to IS NULL)
                 AND (%s=0 OR c.updated_at <= now() - (%s * interval '1 hour'))
               ORDER BY c.updated_at,c.id LIMIT 100 OFFSET %s""",
            (workspace, status, status, status, mine, actor["id"], unassigned, inactive_hours, inactive_hours, offset),
        ).fetchall()


@api.get("/workspaces/{workspace}/scans/{identity}/reviews")
def read_review(workspace: UUID, identity: UUID, request: Request):
    role = workspace_access(request, workspace, api_scope="reviews:read")
    is_api_key = request.headers.get("authorization", "").startswith("Bearer ")
    actor_id = None if is_api_key else user_for(request)["id"]
    with transaction(workspace) as tx:
        case = tx.execute(
            """SELECT c.id,c.run_id,c.status,c.report_fingerprint,c.assigned_to,
                      assignee.email AS assigned_to_email,c.opened_by,opener.email AS opened_by_email,
                      c.created_at,c.updated_at
               FROM review_cases c
               LEFT JOIN users assignee ON assignee.id=c.assigned_to
               LEFT JOIN users opener ON opener.id=c.opened_by
               WHERE c.workspace_id=%s AND c.run_id=%s""",
            (workspace, identity),
        ).fetchone()
        if not case:
            return {"case": None, "events": [], "can_assign": False, "can_decide": False}
        events = tx.execute(
            """SELECT e.id,e.event_type,e.note,e.report_fingerprint,e.created_at,
                      actor.email AS actor_email,e.assigned_to,assignee.email AS assigned_to_email
               FROM review_events e
               LEFT JOIN users actor ON actor.id=e.actor_id
               LEFT JOIN users assignee ON assignee.id=e.assigned_to
               WHERE e.workspace_id=%s AND e.run_id=%s ORDER BY e.created_at,e.id""",
            (workspace, identity),
        ).fetchall()
    is_admin = role in {"owner", "admin"}
    can_decide = bool(is_admin or (actor_id and case["assigned_to"] == actor_id))
    return {"case": case, "events": events, "can_assign": is_admin,
            "can_decide": can_decide and not is_api_key}


class WorkspaceFeedback(Model):
    rating: int | None = Field(default=None, ge=1, le=5)
    message: str = Field(min_length=12, max_length=3000)
    share_with_admins: bool = False

    @field_validator("message")
    @classmethod
    def trim_message(cls, value):
        value = value.strip()
        if len(value) < 12:
            raise ValueError("Please add a little more detail")
        return value


@api.put("/workspaces/{workspace}/scans/{identity}/feedback")
def save_workspace_feedback(workspace: UUID, identity: UUID, data: WorkspaceFeedback, request: Request):
    check_origin(request)
    workspace_access(request, workspace, allow_key=False)
    actor = user_for(request)
    with transaction(workspace) as tx:
        run = tx.execute("SELECT status FROM runs WHERE workspace_id=%s AND id=%s FOR SHARE",
                         (workspace, identity)).fetchone()
        if not run or run["status"] != "completed":
            raise HTTPException(404, "Completed evidence run not found")
        tx.execute(
            """INSERT INTO workspace_feedback(id,workspace_id,run_id,user_id,rating,message,share_with_admins)
               VALUES (%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT(workspace_id,run_id,user_id) DO UPDATE
               SET rating=excluded.rating,message=excluded.message,share_with_admins=excluded.share_with_admins,
                   updated_at=now()""",
            (uuid4(), workspace, identity, actor["id"], data.rating, data.message, data.share_with_admins),
        )
    return {"saved": True}


@api.get("/workspaces/{workspace}/scans/{identity}/feedback")
def read_workspace_feedback(workspace: UUID, identity: UUID, request: Request):
    workspace_access(request, workspace, allow_key=False)
    actor = user_for(request)
    with transaction(workspace) as tx:
        row = tx.execute(
            """SELECT rating,message,share_with_admins FROM workspace_feedback
               WHERE workspace_id=%s AND run_id=%s AND user_id=%s""",
            (workspace, identity, actor["id"]),
        ).fetchone()
    return {"feedback": row}


@api.get("/workspaces/{workspace}/feedback")
def shared_workspace_feedback(workspace: UUID, request: Request, offset: int = Query(default=0, ge=0, le=1000000)):
    workspace_access(request, workspace, "admin", allow_key=False)
    with transaction(workspace) as tx:
        rows = tx.execute(
            """SELECT id,run_id,rating,message,updated_at FROM workspace_feedback
               WHERE workspace_id=%s AND share_with_admins
               ORDER BY updated_at DESC,id DESC LIMIT 51 OFFSET %s""", (workspace, offset),
        ).fetchall()
    return {"items": rows[:50], "has_more": len(rows) > 50}


@api.delete("/workspaces/{workspace}/scans/{identity}/feedback")
def delete_workspace_feedback(workspace: UUID, identity: UUID, request: Request):
    check_origin(request)
    workspace_access(request, workspace, allow_key=False)
    actor = user_for(request)
    with transaction(workspace) as tx:
        tx.execute("""DELETE FROM workspace_feedback
                      WHERE workspace_id=%s AND run_id=%s AND user_id=%s""",
                   (workspace, identity, actor["id"]))
    return {"deleted": True}


@api.get("/workspaces/{workspace}/scans/{identity}/reviews/export")
def export_review(workspace: UUID, identity: UUID, request: Request):
    """Download the signed evidence envelope and its linked review history."""
    workspace_access(request, workspace, api_scope="reviews:read")
    with transaction(workspace) as tx:
        run = tx.execute(
            "SELECT status,report FROM runs WHERE workspace_id=%s AND id=%s",
            (workspace, identity),
        ).fetchone()
        if not run or run["status"] != "completed" or not run["report"]:
            raise HTTPException(404, "Completed evidence report not found")
        report = run["report"]
        fingerprint = report.get("fingerprint", "")
        if not re.fullmatch(r"[a-f0-9]{64}", fingerprint) or not verify(report)["valid"]:
            raise HTTPException(409, "The stored report failed integrity verification")
        case = tx.execute(
            """SELECT id,run_id,status,report_fingerprint,assigned_to,opened_by,created_at,updated_at
               FROM review_cases WHERE workspace_id=%s AND run_id=%s FOR SHARE""",
            (workspace, identity),
        ).fetchone()
        if not case:
            raise HTTPException(404, "No review case exists for this report")
        if case["report_fingerprint"] != fingerprint:
            raise HTTPException(409, "The review case does not match the stored report")
        events = tx.execute(
            """SELECT id,actor_id,event_type,note,assigned_to,report_fingerprint,created_at
               FROM review_events WHERE workspace_id=%s AND run_id=%s ORDER BY created_at,id""",
            (workspace, identity),
        ).fetchall()
        if any(event["report_fingerprint"] != fingerprint for event in events):
            raise HTTPException(409, "Review history contains a different report fingerprint")
    packet = jsonable_encoder({
        "schema_version": "1.1",
        "generated_at": datetime.now(UTC),
        "report": report,
        "review": {"case": case, "events": events},
    })
    authentication = sign(packet, key_from_env())
    authentication.pop("payload")
    packet["authentication"] = authentication
    return JSONResponse(
        jsonable_encoder(packet),
        headers={"Content-Disposition": f'attachment; filename="bergscope-review-{identity}.json"',
                 "Cache-Control": "private, no-store"},
    )


@api.post("/workspaces/{workspace}/scans/{identity}/reviews")
def update_review(workspace: UUID, identity: UUID, data: ReviewAction, request: Request):
    check_origin(request)
    role = workspace_access(request, workspace, "member", allow_key=False)
    actor = user_for(request)
    rate("reviews:" + str(workspace), 60)
    is_admin = role in {"owner", "admin"}
    action = data.action
    if action in {"open", "assign", "reopen"} and not is_admin:
        raise HTTPException(403, "A workspace administrator must manage the review case")
    if action in {"reject", "request_evidence"} and len(data.note.strip()) < 5:
        raise HTTPException(422, "Add a brief reason so the review decision is actionable")

    with transaction(workspace) as tx:
        # Serialize review-case creation and decisions per source report. The
        # report is immutable after completion, but locking the run also closes
        # the unique-key race when two admins open a case at the same time.
        run = tx.execute("""SELECT status,report FROM runs
                             WHERE workspace_id=%s AND id=%s FOR UPDATE""",
                         (workspace, identity)).fetchone()
        if not run or run["status"] != "completed" or not run["report"]:
            raise HTTPException(409, "Reviews require a completed evidence report")
        report = run["report"]
        fingerprint = report.get("fingerprint", "")
        if not re.fullmatch(r"[a-f0-9]{64}", fingerprint) or not verify(report)["valid"]:
            raise HTTPException(409, "The stored report failed integrity verification")

        case = tx.execute("""SELECT id,status,report_fingerprint,assigned_to,updated_at FROM review_cases
                             WHERE workspace_id=%s AND run_id=%s FOR UPDATE""",
                          (workspace, identity)).fetchone()
        if action == "open":
            if case:
                raise HTTPException(409, "A review case already exists for this report")
            if data.assigned_to:
                member = tx.execute("""SELECT 1 FROM memberships WHERE workspace_id=%s AND user_id=%s""",
                                    (workspace, data.assigned_to)).fetchone()
                if not member:
                    raise HTTPException(422, "The reviewer must be a member of this workspace")
            case_id = uuid4()
            tx.execute("""INSERT INTO review_cases(workspace_id,run_id,id,status,report_fingerprint,assigned_to,opened_by)
                          VALUES (%s,%s,%s,'pending',%s,%s,%s)""",
                       (workspace, identity, case_id, fingerprint, data.assigned_to, actor["id"]))
            event_type = "opened"
        else:
            if not case:
                raise HTTPException(404, "Open a review case before recording a decision")
            if data.expected_updated_at is not None and case["updated_at"] != data.expected_updated_at:
                raise HTTPException(409, "This review changed since you opened it. Refresh before recording a decision.")
            if case["report_fingerprint"] != fingerprint:
                raise HTTPException(409, "The report fingerprint changed; this case cannot be updated")
            case_id = case["id"]
            if action == "assign":
                if case["status"] not in {"pending", "more_evidence"}:
                    raise HTTPException(409, "Reopen this case before changing its reviewer")
                if not data.assigned_to:
                    raise HTTPException(422, "Select a workspace reviewer")
                member = tx.execute("""SELECT 1 FROM memberships WHERE workspace_id=%s AND user_id=%s""",
                                    (workspace, data.assigned_to)).fetchone()
                if not member:
                    raise HTTPException(422, "The reviewer must be a member of this workspace")
                tx.execute("""UPDATE review_cases SET assigned_to=%s,updated_at=now()
                              WHERE workspace_id=%s AND run_id=%s""",
                           (data.assigned_to, workspace, identity))
                event_type = "assigned"
            elif action == "reopen":
                if case["status"] == "pending":
                    raise HTTPException(409, "This review case is already open")
                tx.execute("""UPDATE review_cases SET status='pending',updated_at=now()
                              WHERE workspace_id=%s AND run_id=%s""", (workspace, identity))
                event_type = "reopened"
            else:
                if not is_admin and case["assigned_to"] != actor["id"]:
                    raise HTTPException(403, "Only the assigned reviewer or an administrator can decide")
                if case["status"] not in {"pending", "more_evidence"}:
                    raise HTTPException(409, "Reopen this case before changing its decision")
                status_by_action = {"approve": "approved", "reject": "rejected",
                                    "request_evidence": "more_evidence"}
                next_status = status_by_action[action]
                tx.execute("""UPDATE review_cases SET status=%s,updated_at=now()
                              WHERE workspace_id=%s AND run_id=%s""",
                           (next_status, workspace, identity))
                event_type = next_status if action in {"approve", "reject"} else action

        tx.execute(
            """INSERT INTO review_events(id,workspace_id,run_id,actor_id,event_type,note,assigned_to,report_fingerprint)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (uuid4(), workspace, identity, actor["id"], event_type, data.note.strip(),
             data.assigned_to if action in {"open", "assign"} else None, fingerprint),
        )
        if event_type in {"approved", "rejected"}:
            tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'review_decided')", (workspace,))
        return {"case_id": case_id, "event": event_type, "report_fingerprint": fingerprint}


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
        complete = tx.execute("""SELECT extract(epoch FROM (min(t.happened_at)-w.created_at))::int AS time_to_complete
                                 FROM workspaces w LEFT JOIN telemetry t ON t.workspace_id=w.id
                                 AND t.name='scan_coverage_complete' WHERE w.id=%s GROUP BY w.created_at""",
                              (workspace,)).fetchone()
        retention = tx.execute("""SELECT count(DISTINCT date_trunc('week',happened_at)) AS active_weeks,
                                  count(DISTINCT date_trunc('day',happened_at)) AS active_days
                                  FROM telemetry WHERE workspace_id=%s AND name='scan_completed'
                                  AND happened_at >= now()-interval '90 days'""", (workspace,)).fetchone()
        sources = tx.execute("""SELECT CASE WHEN report->'payload'->>'source'='Synthetic sandbox'
                                   THEN 'synthetic' ELSE kind END AS kind,count(*) AS completed,
                                 count(*) FILTER (WHERE coalesce(jsonb_array_length(report->'payload'->'coverageIssues'),1)=0
                                   AND coalesce(report->'payload'->'options'->>'lifecycle_pending','false')='false') AS coverage_complete
                                 FROM runs WHERE workspace_id=%s AND status='completed' AND report IS NOT NULL
                                 GROUP BY 1 ORDER BY 1""", (workspace,)).fetchall()
        private_value = tx.execute("""SELECT
            extract(epoch FROM (min(r.changed_at)-w.created_at))::int AS first_seconds,
            extract(epoch FROM (min(r.changed_at) FILTER (
                WHERE coalesce(jsonb_array_length(r.report->'payload'->'coverageIssues'),1)=0
                AND coalesce(r.report->'payload'->'options'->>'lifecycle_pending','false')='false'
            )-w.created_at))::int AS complete_seconds
            FROM workspaces w LEFT JOIN runs r ON r.workspace_id=w.id
              AND r.status='completed' AND r.report IS NOT NULL
              AND coalesce(r.report->'payload'->>'source','') <> 'Synthetic sandbox'
            WHERE w.id=%s GROUP BY w.created_at""", (workspace,)).fetchone()
    return {"events": events, "activity": activity, "timeToValueSeconds": conversion["time_to_value"],
            "timeToCompleteSeconds": complete["time_to_complete"],
            "retention90Days": retention, "retainedRunsBySource": sources,
            "firstNonSyntheticRunSeconds": private_value["first_seconds"],
            "firstNonSyntheticCompleteSeconds": private_value["complete_seconds"]}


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
        data = tx.execute("SELECT provider,status,plan,past_due_ends_at FROM billing_accounts WHERE workspace_id=%s",
                          (workspace,)).fetchone()
        invoices = tx.execute("""SELECT provider,provider_invoice,currency,minor_amount,paid_at FROM invoices
                                 WHERE workspace_id=%s ORDER BY paid_at DESC,provider DESC,provider_invoice DESC
                                 LIMIT 51""", (workspace,)).fetchall()
        profile = tx.execute("SELECT buyer_name,country,tax_id FROM billing_profiles WHERE workspace_id=%s",
                             (workspace,)).fetchone()
        scope = tx.execute("SELECT bucket,prefix,bound_at FROM workspace_plan_scopes WHERE workspace_id=%s",
                           (workspace,)).fetchone()
        checkout_pending = tx.execute("""SELECT provider,plan,expires_at FROM checkout_reservations
                                         WHERE workspace_id=%s AND expires_at > now()""", (workspace,)).fetchone()
        maximum, table_limit = limits(tx, workspace)
        allowed_monitors = monitor_limit(tx, workspace)
        usage = tx.execute(f"""SELECT count(*) AS n, {MONTH_RESET_SQL} AS resets_at FROM run_usage
                               WHERE workspace_id=%s AND created_at >= {MONTH_START_SQL}""", (workspace,)).fetchone()
    enabled = [provider for provider in ("stripe", "paddle", "dodo")
               if all(provider_checkout_ready(provider, plan) for plan in PLANS)]
    return {"account": data, "paidAccess": bool(data and data["plan"] in PLANS and account_has_paid_access(data)),
            "runLimit": maximum, "usedRuns": usage["n"], "resetsAt": usage["resets_at"], "tableLimit": table_limit,
            "monitorLimit": allowed_monitors, "providers": enabled, "checkoutPending": checkout_pending,
            "invoices": invoices[:50], "invoicesHaveMore": len(invoices) > 50, "profile": profile, "scope": scope}


@api.get("/workspaces/{workspace}/billing/invoices")
def billing_invoices(workspace: UUID, request: Request, offset: int = Query(default=0, ge=0, le=1000000)):
    workspace_access(request, workspace, "owner", allow_key=False)
    with transaction(workspace) as tx:
        rows = tx.execute("""SELECT provider,provider_invoice,currency,minor_amount,paid_at FROM invoices
                             WHERE workspace_id=%s ORDER BY paid_at DESC,provider DESC,provider_invoice DESC
                             LIMIT 51 OFFSET %s""", (workspace, offset)).fetchall()
    return {"invoices": rows[:50], "haveMore": len(rows) > 50}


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
    with transaction(workspace) as tx:
        tx.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (workspace,))
        existing = tx.execute("SELECT status FROM billing_accounts WHERE workspace_id=%s", (workspace,)).fetchone()
        if existing and existing["status"] in {"active", "trialing", "on_trial", "trial", "past_due"}:
            raise HTTPException(409, "This workspace already has a subscription. Use the billing portal to manage it.")
        reservation = tx.execute("""SELECT id,provider,plan,checkout_url FROM checkout_reservations
                                    WHERE workspace_id=%s AND expires_at > now()""", (workspace,)).fetchone()
        if reservation:
            if reservation["provider"] == data.provider and reservation["plan"] == data.plan and reservation["checkout_url"]:
                return {"url": reservation["checkout_url"]}
            if reservation["provider"] != data.provider or reservation["plan"] != data.plan:
                raise HTTPException(409, "A checkout is already in progress. Finish it or try again after it expires.")
            if data.provider not in {"dodo", "stripe"}:
                raise HTTPException(409, "Checkout is being prepared. Try again after the reservation expires.")
            reservation_id = reservation["id"]
        else:
            reservation_id = uuid4()
            tx.execute("""INSERT INTO checkout_reservations(workspace_id,id,provider,plan,expires_at)
                      VALUES (%s,%s,%s,%s,now()+interval '15 minutes')
                      ON CONFLICT(workspace_id) DO UPDATE SET id=excluded.id,provider=excluded.provider,
                      plan=excluded.plan,checkout_url=NULL,expires_at=excluded.expires_at,created_at=now()""",
                       (workspace, reservation_id, data.provider, data.plan))
    try:
        url = checkout(data.provider, data.plan, workspace, user_for(request)["email"], idempotency_key=reservation_id)
    except (LookupError, httpx.HTTPError, stripe.StripeError):
        # A provider may have accepted a request before a network timeout. Keep
        # the short reservation until expiry to avoid immediate duplicate sessions.
        raise HTTPException(503, "Billing checkout is unavailable") from None
    with transaction(workspace) as tx:
        tx.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (workspace,))
        saved = tx.execute("""UPDATE checkout_reservations SET checkout_url=%s,expires_at=now()+interval '15 minutes'
                              WHERE workspace_id=%s AND id=%s AND expires_at > now() RETURNING id""",
                           (url, workspace, reservation_id)).fetchone()
        if not saved:
            raise HTTPException(409, "Checkout reservation expired. Refresh billing before trying again.")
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
    if account["provider"] == "dodo":
        try:
            return {"url": dodo_customer_portal(account["customer"])}
        except (LookupError, httpx.HTTPError, KeyError, ValueError):
            raise HTTPException(503, "Billing portal unavailable") from None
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
