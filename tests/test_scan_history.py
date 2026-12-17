from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_scan_history_filters_are_workspace_scoped_and_bounded(monkeypatch):
    workspace = uuid4()
    calls = []
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: None)

    class Result:
        def fetchall(self):
            return [{"id": "example", "status": "completed"}]

    class Transaction:
        def execute(self, query, params):
            calls.append((query, params))
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/scans?offset=100&search=warehouse&status=completed")
        assert response.status_code == 200
        assert response.json()[0]["status"] == "completed"
        assert client.get(f"/api/workspaces/{workspace}/scans?offset=-1").status_code == 422
        assert client.get(f"/api/workspaces/{workspace}/scans?status=invalid").status_code == 422
    assert calls[0][1] == (workspace, "completed", "completed", "warehouse", "warehouse", "warehouse", "warehouse", 100)
    assert "workspace_id=%s" in calls[0][0] and "LIMIT 100 OFFSET %s" in calls[0][0]
