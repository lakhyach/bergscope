from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_new_reset_does_not_invalidate_previously_delivered_links(monkeypatch):
    queries = []
    user = uuid4()
    class Transaction:
        def execute(self, query, params):
            queries.append((query, params))
            return type("Result", (), {"fetchone": lambda self: {"id": user}})()

    @contextmanager
    def transaction():
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setenv("RESEND_API_KEY", "test")
    monkeypatch.setenv("EMAIL_FROM", "test@example.com")
    monkeypatch.setattr(api_module.httpx, "post", lambda *a, **kw: type("Response", (), {"raise_for_status": lambda self: None})())
    api_module.deliver_password_reset("a@example.com")
    deletion = next(query for query, _ in queries if "DELETE FROM password_resets" in query)
    assert "user_id" not in deletion
    assert "expires_at<=now()" in deletion


def test_reset_request_is_uniform_and_requires_origin(monkeypatch):
    sent = []
    monkeypatch.setenv("APP_ORIGIN", "https://bergscope.com")
    monkeypatch.setenv("RESEND_API_KEY", "test")
    monkeypatch.setenv("EMAIL_FROM", "test@example.com")
    monkeypatch.setattr(api_module, "rate", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(api_module, "deliver_password_reset", sent.append)
    with TestClient(api_module.app) as client:
        assert client.post("/api/auth/password-reset/request", json={"email": "a@example.com"}).status_code == 403
        response = client.post("/api/auth/password-reset/request", headers={"Origin": "https://bergscope.com"},
                               json={"email": "A@example.com"})
    assert response.status_code == 202
    assert response.json() == {"accepted": True}
    assert sent == ["a@example.com"]


def test_reset_consumes_token_and_revokes_sessions(monkeypatch):
    user = uuid4()
    queries = []
    token = "a" * 43
    monkeypatch.setenv("APP_ORIGIN", "https://bergscope.com")
    monkeypatch.setattr(api_module, "rate", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(api_module, "PASSWORDS", type("Hasher", (), {"hash": staticmethod(lambda _: "hashed")})())

    class Result:
        def fetchone(self):
            return {"user_id": user}

    class Transaction:
        def execute(self, query, params):
            queries.append((query, params))
            return Result()

    @contextmanager
    def transaction():
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.post("/api/auth/password-reset/complete", headers={"Origin": "https://bergscope.com"},
                               json={"token": token, "password": "a long password"})
    assert response.status_code == 200
    assert "FOR UPDATE OF u" in queries[0][0]
    assert queries[0][1] == (api_module.digest(token),)
    assert "expires_at>now()" in queries[1][0]
    assert "UPDATE users" in queries[2][0]
    assert "DELETE FROM sessions" in queries[3][0]
    assert "DELETE FROM password_resets" in queries[4][0]


def test_expired_reset_is_rejected(monkeypatch):
    class Transaction:
        def execute(self, *_args):
            return type("Result", (), {"fetchone": lambda self: None})()

    @contextmanager
    def transaction():
        yield Transaction()

    monkeypatch.setenv("APP_ORIGIN", "https://bergscope.com")
    monkeypatch.setattr(api_module, "rate", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.post("/api/auth/password-reset/complete", headers={"Origin": "https://bergscope.com"},
                               json={"token": "a" * 43, "password": "a long password"})
    assert response.status_code == 400
