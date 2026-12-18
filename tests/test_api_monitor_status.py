from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_monitor_list_exposes_last_attempt_and_successful_scan(monkeypatch):
    workspace = uuid4()
    expected = [{
        "id": uuid4(), "name": "warehouse review", "schedule_hours": 24,
        "next_run": "2026-12-15T12:00:00Z", "enabled": True,
        "last_run_status": "failed", "last_run_at": "2026-12-14T12:00:00Z",
        "last_run_error": None,
        "last_success_at": "2026-12-13T12:00:00Z", "last_failure_at": "2026-12-14T12:00:00Z",
        "scope_state": "allowed",
    }]
    executed = {}

    class Result:
        def fetchall(self):
            return expected

    class Transaction:
        def execute(self, query, params):
            executed["query"] = query
            executed["params"] = params
            return Result()

    @contextmanager
    def transaction(scope):
        executed["scope"] = scope
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda request, target, **kwargs: "member")

    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/monitors")

    assert response.status_code == 200
    assert response.json()[0]["last_run_status"] == "failed"
    assert response.json()[0]["last_success_at"] == "2026-12-13T12:00:00Z"
    assert response.json()[0]["last_failure_at"] == "2026-12-14T12:00:00Z"
    assert executed["scope"] == workspace
    assert executed["params"] == (workspace,)
    assert "LEFT JOIN LATERAL" in executed["query"]
    assert "max(r.changed_at) FILTER (WHERE r.status='completed')" in executed["query"]
    assert "b.status='past_due' AND b.past_due_ends_at > now()" in executed["query"]
