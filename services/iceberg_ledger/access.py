import hmac
import os
import secrets
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException, Request

from .db import digest, transaction

PASSWORDS = PasswordHasher(time_cost=3, memory_cost=32768, parallelism=2)
DUMMY = PASSWORDS.hash(secrets.token_urlsafe())
COOKIE = "ledger_session"
RANK = {"member": 1, "admin": 2, "owner": 3}
TTL = 14 * 86400


def check_origin(request: Request):
    if request.headers.get("authorization", "").startswith("Bearer "):
        return
    if request.headers.get("origin") != os.environ.get("APP_ORIGIN", "http://localhost:3000"):
        raise HTTPException(403, "Origin is not allowed")


def user_for(request: Request):
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Sign in to continue")
    with transaction() as tx:
        result = tx.execute(
            """SELECT users.id, users.email FROM sessions JOIN users ON users.id=sessions.user_id
               WHERE digest=%s AND expires_at>now()""", (digest(token),),
        ).fetchone()
    if not result:
        raise HTTPException(401, "Session has expired")
    return result


def workspace_access(request: Request, workspace: UUID, required="member", allow_key=True, api_scope=None):
    authorization = request.headers.get("authorization", "")
    if authorization.startswith("Bearer "):
        if not allow_key or required != "member":
            raise HTTPException(403, "This action requires a workspace session")
        if not api_scope:
            raise HTTPException(403, "This action requires a session or an explicitly scoped API key")
        key = authorization.removeprefix("Bearer ")
        if not key.startswith("il_") or len(key) > 120:
            raise HTTPException(401, "Invalid API key")
        with transaction() as tx:
            match = tx.execute(
                """UPDATE api_keys SET last_used_at=now(), request_count=request_count+1
                   WHERE digest=%s AND workspace_id=%s AND (expires_at IS NULL OR expires_at>now())
                     AND scopes ? %s
                     AND EXISTS (SELECT 1 FROM memberships m WHERE m.workspace_id=api_keys.workspace_id
                                 AND m.user_id=api_keys.created_by AND m.role IN ('owner','admin'))
                   RETURNING id,request_count""",
                (digest(key), workspace, api_scope),
            ).fetchone()
        if not match:
            raise HTTPException(403, "Workspace access denied")
        return "member"
    user = user_for(request)
    with transaction() as tx:
        membership = tx.execute("SELECT role FROM memberships WHERE user_id=%s AND workspace_id=%s",
                                (user["id"], workspace)).fetchone()
    if not membership or RANK[membership["role"]] < RANK[required]:
        raise HTTPException(403, "Workspace access denied")
    return membership["role"]


def session_cookie(response, tx, user):
    token = secrets.token_urlsafe(32)
    tx.execute("INSERT INTO sessions(digest,user_id) VALUES (%s,%s)", (digest(token), user))
    response.set_cookie(COOKIE, token, max_age=TTL, httponly=True,
                        secure=os.environ.get("APP_ORIGIN", "").startswith("https:"), samesite="lax")


def check_password(stored, supplied):
    try:
        return PASSWORDS.verify(stored or DUMMY, supplied) and bool(stored)
    except VerificationError:
        return False


def oauth_state_matches(request, state):
    supplied = request.cookies.get("ledger_oauth_state", "")
    return bool(supplied and state and hmac.compare_digest(supplied, state))
