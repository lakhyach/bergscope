from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_alert_acknowledgement_is_admin_session_only_and_audited(monkeypatch):
    workspace, run_id, actor = uuid4(), uuid4(), uuid4()
    acknowledged_at = "2026-12-14T12:00:00Z"
    executed = {"queries": []}

    class Result:
        def fetchone(self):
            return {"acknowledged_at": acknowledged_at, "acknowledged_by": actor}

    class Transaction:
        def execute(self, query, params):
            executed["queries"].append((query, params))
            executed.update(query=query, params=params)
            return Result()

    @contextmanager
    def transaction(scope):
        executed["scope"] = scope
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda request, target, required, allow_key:
                        executed.update(required=required, allow_key=allow_key))
    monkeypatch.setattr(api_module, "user_for", lambda request: {"id": actor})

    with TestClient(api_module.app) as client:
        response = client.post(
            f"/api/workspaces/{workspace}/alerts/{run_id}/plan_limit/acknowledge", json={}
        )

    assert response.status_code == 200
    assert response.json() == {"acknowledged": True, "acknowledged_at": acknowledged_at,
                               "acknowledged_by": str(actor)}
    assert executed["scope"] == workspace
    assert executed["required"] == "admin"
    assert executed["allow_key"] is False
    assert executed["params"] == (actor, workspace, run_id, "plan_limit")
    assert "acknowledged_at IS NULL" in executed["queries"][0][0]
    assert "UPDATE alert_incidents" in executed["queries"][1][0]


def test_alert_acknowledgement_rejects_unknown_kinds(monkeypatch):
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    accessed = []
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: accessed.append(True))
    workspace, run_id = uuid4(), uuid4()

    with TestClient(api_module.app) as client:
        response = client.post(
            f"/api/workspaces/{workspace}/alerts/{run_id}/unknown/acknowledge", json={}
        )

    assert response.status_code == 404
    assert accessed == []
