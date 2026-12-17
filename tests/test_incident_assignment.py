from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_incident_assignment_requires_workspace_member(monkeypatch):
    workspace, incident, actor, assignee = (uuid4() for _ in range(4))
    queries = []
    monkeypatch.setattr(api_module, "check_origin", lambda *_: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kw: None)
    monkeypatch.setattr(api_module, "user_for", lambda *_: {"id": actor})

    class Result:
        def __init__(self, row):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, params):
            queries.append((query, params))
            if "SELECT status FROM alert_incidents" in query:
                return Result({"status": "open"})
            return Result(None)

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.post(f"/api/workspaces/{workspace}/alert-incidents/{incident}/assignment",
                               json={"assignee": str(assignee)})
    assert response.status_code == 422
    assert not any("UPDATE alert_incidents" in query for query, _ in queries)


def test_resolved_incident_cannot_be_reassigned(monkeypatch):
    workspace, incident, actor = (uuid4() for _ in range(3))
    monkeypatch.setattr(api_module, "check_origin", lambda *_: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kw: None)
    monkeypatch.setattr(api_module, "user_for", lambda *_: {"id": actor})

    class Transaction:
        def execute(self, query, params):
            return self

        def fetchone(self):
            return {"status": "resolved"}

    @contextmanager
    def transaction(scope):
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        assert client.post(f"/api/workspaces/{workspace}/alert-incidents/{incident}/assignment",
                           json={"assignee": None}).status_code == 409
