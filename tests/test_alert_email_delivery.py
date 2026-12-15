from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module
from iceberg_ledger import worker


def test_email_preference_requires_provider_configuration(monkeypatch):
    workspace, actor = uuid4(), uuid4()
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("EMAIL_FROM", "Bergscope <hello@example.com>")
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: "owner")
    monkeypatch.setattr(api_module, "user_for", lambda request: {"id": actor})

    @contextmanager
    def transaction(scope):
        assert scope == workspace

        class Transaction:
            def execute(self, query, params):
                assert "INSERT INTO notification_preferences" in query
                assert params == (workspace, actor, True)

        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.put(
            f"/api/workspaces/{workspace}/notification-preferences", json={"email_alerts": True}
        )

    assert response.status_code == 503


def test_member_can_opt_in_when_email_provider_is_configured(monkeypatch):
    workspace, actor = uuid4(), uuid4()
    monkeypatch.setenv("RESEND_API_KEY", "test-only")
    monkeypatch.setenv("EMAIL_FROM", "Bergscope <hello@example.com>")
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    access = []
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: access.append((args, kwargs)) or "member")
    monkeypatch.setattr(api_module, "user_for", lambda request: {"id": actor})

    @contextmanager
    def transaction(scope):
        assert scope == workspace

        class Transaction:
            def execute(self, query, params):
                assert "INSERT INTO notification_preferences" in query
                assert params == (workspace, actor, True)

        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.put(
            f"/api/workspaces/{workspace}/notification-preferences", json={"email_alerts": True}
        )

    assert response.status_code == 200
    assert response.json() == {"email_alerts": True}
    assert access[0][0][1:] == (workspace, "member")
    assert access[0][1] == {"allow_key": False}


def test_member_opt_out_cancels_queued_deliveries(monkeypatch):
    workspace, actor = uuid4(), uuid4()
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: "member")
    monkeypatch.setattr(api_module, "user_for", lambda request: {"id": actor})
    executed = []

    @contextmanager
    def transaction(scope):
        assert scope == workspace

        class Transaction:
            def execute(self, query, params):
                executed.append((query, params))

        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.put(
            f"/api/workspaces/{workspace}/notification-preferences", json={"email_alerts": False}
        )

    assert response.status_code == 200
    assert response.json() == {"email_alerts": False}
    assert len(executed) == 2
    assert "UPDATE alert_deliveries SET status='cancelled'" in executed[1][0]
    assert executed[1][1] == (workspace, actor)


def test_opted_in_alert_email_is_idempotent_and_contains_no_source_details(monkeypatch):
    workspace, delivery_id = uuid4(), uuid4()
    now = datetime(2026, 12, 15, 12, tzinfo=UTC)
    actions = []
    class Rows:
        def __init__(self, rows=()):
            self.rows = list(rows)

        def fetchall(self):
            return self.rows

        def fetchone(self):
            return self.rows[0] if self.rows else None

    class Transaction:
        def execute(self, query, params=()):
            actions.append((query, params))
            if "SELECT id FROM workspaces" in query:
                return Rows([{"id": workspace}])
            if "WITH due AS" in query:
                assert params == (workspace,)
                return Rows([{"id": delivery_id, "kind": "storage_leak", "attempt_count": 1,
                              "user_id": uuid4(),
                              "email": "operator@example.test", "name": "Lakehouse team", "created_at": now}])
            if "SELECT email_alerts FROM notification_preferences" in query:
                return Rows([{"email_alerts": True}])
            return Rows()

    @contextmanager
    def transaction(scope=None):
        if scope is not None:
            assert scope == workspace
        yield Transaction()

    class Response:
        def raise_for_status(self):
            return None

    requests = []

    def post(url, **kwargs):
        requests.append((url, kwargs))
        return Response()

    monkeypatch.setattr(worker, "transaction", transaction)
    monkeypatch.setattr(worker.httpx, "post", post)
    monkeypatch.setenv("RESEND_API_KEY", "test-only")
    monkeypatch.setenv("EMAIL_FROM", "Bergscope <hello@example.com>")
    monkeypatch.setenv("APP_ORIGIN", "https://bergscope.example")

    result = worker.deliver_alert_notifications.run()

    assert result == {"sent": 1, "failed": 0, "pending": 0, "cancelled": 0, "disabled": False}
    assert len(requests) == 1
    url, request = requests[0]
    assert url == "https://api.resend.com/emails"
    assert request["headers"]["Idempotency-Key"] == f"bergscope-alert-{delivery_id}"
    message = request["json"]["text"]
    assert "Lakehouse team" in message
    assert "https://bergscope.example/workspace" in message
    assert "s3://" not in message and "object.parquet" not in message
    assert any("SET status='sent'" in query for query, _ in actions)


@pytest.mark.parametrize(
    ("status", "error_body", "expected_status"),
    [
        (503, {}, "pending"),
        (409, {"name": "concurrent_idempotent_requests"}, "pending"),
        (409, {"name": "invalid_idempotent_request"}, "failed"),
    ],
)
def test_provider_error_uses_bounded_backoff_and_retries_safe_conflicts(
    monkeypatch, status, error_body, expected_status
):
    workspace, delivery_id = uuid4(), uuid4()

    class Rows:
        def __init__(self, rows=()):
            self.rows = list(rows)

        def fetchall(self):
            return self.rows

        def fetchone(self):
            return self.rows[0] if self.rows else None

    updates = []

    class Transaction:
        def execute(self, query, params=()):
            if "SELECT id FROM workspaces" in query:
                return Rows([{"id": workspace}])
            if "WITH due AS" in query:
                return Rows([{"id": delivery_id, "kind": "storage_leak", "attempt_count": 2,
                              "user_id": uuid4(),
                              "email": "operator@example.test", "name": "Lakehouse team",
                              "created_at": datetime.now(UTC)}])
            if "SELECT email_alerts FROM notification_preferences" in query:
                return Rows([{"email_alerts": True}])
            updates.append((query, params))
            return Rows()

    @contextmanager
    def transaction(scope=None):
        yield Transaction()

    class Response:
        status_code = status

        def raise_for_status(self):
            import httpx

            request = httpx.Request("POST", "https://api.resend.com/emails")
            response = httpx.Response(status, json=error_body, request=request)
            raise httpx.HTTPStatusError("provider unavailable", request=request, response=response)

    monkeypatch.setattr(worker, "transaction", transaction)
    monkeypatch.setattr(worker.httpx, "post", lambda *_args, **_kwargs: Response())
    monkeypatch.setenv("RESEND_API_KEY", "test-only")
    monkeypatch.setenv("EMAIL_FROM", "Bergscope <hello@example.com>")

    result = worker.deliver_alert_notifications.run()

    pending = int(expected_status == "pending")
    failed = int(expected_status == "failed")
    assert result == {"sent": 0, "failed": failed, "pending": pending,
                      "cancelled": 0, "disabled": False}
    query, params = updates[0]
    assert "SET status=%s" in query
    assert params[0] == expected_status
    assert params[2] == f"Email provider returned HTTP {status}"
    if expected_status == "pending":
        assert params[1] > datetime.now(UTC)
