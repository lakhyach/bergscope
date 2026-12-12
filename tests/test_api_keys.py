from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

from iceberg_ledger import access, api


def bearer_request(key: str) -> Request:
    return Request({
        "type": "http",
        "method": "GET",
        "path": "/api/test",
        "headers": [(b"authorization", f"Bearer {key}".encode())],
        "query_string": b"",
        "server": ("testserver", 80),
        "client": ("127.0.0.1", 12345),
        "scheme": "https",
    })


class Result:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


def test_api_key_auth_updates_last_used_and_rejects_expired_key(monkeypatch):
    workspace = uuid4()
    key = "il_test-secret"
    statements = []

    class Transaction:
        def execute(self, statement, parameters):
            statements.append((statement, parameters))
            return Result({"id": uuid4()} if "UPDATE api_keys" in statement else None)

    @contextmanager
    def transaction():
        yield Transaction()

    monkeypatch.setattr(access, "transaction", transaction)

    assert access.workspace_access(bearer_request(key), workspace) == "member"
    statement, parameters = statements[0]
    assert "SET last_used_at=now()" in statement
    assert "expires_at IS NULL OR expires_at>now()" in statement
    assert parameters == (sha256(key.encode()).hexdigest(), workspace)

    class ExpiredTransaction:
        def execute(self, *_):
            return Result(None)

    @contextmanager
    def expired_transaction():
        yield ExpiredTransaction()

    monkeypatch.setattr(access, "transaction", expired_transaction)
    with pytest.raises(HTTPException) as error:
        access.workspace_access(bearer_request(key), workspace)
    assert error.value.status_code == 403


def test_api_key_creation_sets_requested_expiration_and_returns_secret_once(monkeypatch):
    workspace, user_id = uuid4(), uuid4()
    insert = {}

    class Transaction:
        def execute(self, statement, parameters):
            insert.update(statement=statement, parameters=parameters)

    @contextmanager
    def transaction():
        yield Transaction()

    monkeypatch.setattr(api, "check_origin", lambda _request: None)
    monkeypatch.setattr(api, "workspace_access", lambda *_args, **_kwargs: "admin")
    monkeypatch.setattr(api, "user_for", lambda _request: {"id": user_id})
    monkeypatch.setattr(api, "transaction", transaction)

    before = datetime.now(UTC)
    result = api.create_key(workspace, api.ApiKeyRequest(name="CI integration", expires_in_days=30),
                            bearer_request("session-placeholder"))
    after = datetime.now(UTC)

    token = result["token"]
    assert token.startswith("il_")
    assert result["id"] == insert["parameters"][3]
    assert insert["parameters"][:3] == (sha256(token.encode()).hexdigest(), workspace, user_id)
    assert insert["parameters"][4] == "CI integration"
    assert "expires_at" in insert["statement"]
    expected = timedelta(days=30)
    assert before + expected <= result["expires_at"] <= after + expected


@pytest.mark.parametrize("days", [0, 366])
def test_api_key_expiration_is_bounded(days):
    with pytest.raises(ValidationError):
        api.ApiKeyRequest(name="Integration", expires_in_days=days)


def test_api_key_expiration_defaults_to_ninety_days():
    assert api.ApiKeyRequest(name="Integration").expires_in_days == 90
