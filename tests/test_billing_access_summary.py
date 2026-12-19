from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


@pytest.mark.parametrize(("status", "plan", "days", "expected"), [
    ("active", "platform", None, True),
    ("past_due", "platform", 1, True),
    ("past_due", "platform", -1, False),
    ("past_due", "platform", None, False),
    ("active", "unmapped", None, False),
    ("cancelled", "platform", None, False),
])
def test_billing_summary_reports_actual_paid_access(monkeypatch, status, plan, days, expected):
    workspace = uuid4()
    deadline = datetime.now(UTC) + timedelta(days=days) if days is not None else None
    account = {"provider": "dodo", "status": status, "plan": plan, "past_due_ends_at": deadline}

    class Result:
        def __init__(self, row):
            self.row = row

        def fetchone(self):
            return self.row

        def fetchall(self):
            return []

    class Transaction:
        def execute(self, query, _params=()):
            if "FROM billing_accounts" in query:
                return Result(account)
            if "count(*)" in query:
                assert "AT TIME ZONE 'UTC'" in query
                return Result({"n": 0, "resets_at": datetime(2027, 1, 1, tzinfo=UTC)})
            return Result(None)

    @contextmanager
    def transaction(_workspace):
        yield Transaction()

    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "owner")
    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "limits", lambda *_args: (3, 1))
    monkeypatch.setattr(api_module, "monitor_limit", lambda *_args: 1)
    monkeypatch.setattr(api_module, "provider_checkout_ready", lambda *_args: False)
    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/billing")
    assert response.status_code == 200
    assert response.json()["paidAccess"] is expected
    assert response.json()["resetsAt"].startswith("2027-01-01T00:00:00")
