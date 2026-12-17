from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_incident_feed_is_workspace_scoped_and_alert_read_authorized(monkeypatch):
    workspace, identity, run_id = uuid4(), uuid4(), uuid4()
    expected = [{"id": identity, "kind": "storage_leak", "status": "open", "latest_run_id": run_id}]
    accessed = []

    class Result:
        def fetchall(self):
            return expected

    class Transaction:
        def execute(self, query, params):
            assert "WHERE i.workspace_id=%s" in query
            assert params == (workspace, 0)
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda request, target, **kwargs:
                        accessed.append((target, kwargs)) or "member")

    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/alert-incidents")

    assert response.status_code == 200
    assert response.json()[0]["id"] == str(identity)
    assert accessed == [(workspace, {"api_scope": "alerts:read"})]


def test_incident_feed_accepts_bounded_offset(monkeypatch):
    workspace = uuid4()
    queries = []

    class Result:
        def fetchall(self):
            return []

    class Transaction:
        def execute(self, query, params):
            queries.append((query, params))
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: None)
    with TestClient(api_module.app) as client:
        assert client.get(f"/api/workspaces/{workspace}/alert-incidents?offset=100").status_code == 200
        assert client.get(f"/api/workspaces/{workspace}/alert-incidents?offset=-1").status_code == 422
    assert queries[0][1] == (workspace, 100)
    assert "OFFSET %s" in queries[0][0]


def test_incident_acknowledgement_requires_admin_session(monkeypatch):
    workspace, identity, actor = uuid4(), uuid4(), uuid4()
    acknowledged_at = "2026-12-15T12:00:00Z"
    executed = []

    class Result:
        def fetchone(self):
            return {"acknowledged_at": acknowledged_at, "acknowledged_by": actor}

    class Transaction:
        def execute(self, query, params):
            executed.append((query, params))
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    access = []
    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda request, target, role, allow_key:
                        access.append((target, role, allow_key)))
    monkeypatch.setattr(api_module, "user_for", lambda request: {"id": actor})

    with TestClient(api_module.app) as client:
        response = client.post(f"/api/workspaces/{workspace}/alert-incidents/{identity}/acknowledge", json={})

    assert response.status_code == 200
    assert response.json() == {"acknowledged": True, "acknowledged_at": acknowledged_at,
                               "acknowledged_by": str(actor)}
    assert access == [(workspace, "admin", False)]
    assert executed[0][1] == (actor, workspace, identity)
    assert "status='open'" in executed[0][0]
