from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_incident_events_are_workspace_scoped_and_paginated(monkeypatch):
    workspace, incident, run = uuid4(), uuid4(), uuid4()
    calls, access = [], []
    exists = True

    class Result:
        def fetchone(self):
            return {"id": incident} if exists else None

        def fetchall(self):
            return [{"run_id": run, "fingerprint": "a" * 64}]

    class Transaction:
        def execute(self, query, params):
            calls.append(params)
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: access.append(kwargs))
    with TestClient(api_module.app) as client:
        url = f"/api/workspaces/{workspace}/alert-incidents/{incident}/events"
        response = client.get(url + "?offset=50")
        assert response.status_code == 200
        assert response.json()[0]["run_id"] == str(run)
        assert calls == [(workspace, incident), (workspace, incident, 50)]
        assert access == [{"api_scope": "alerts:read"}]
        assert client.get(url + "?offset=-1").status_code == 422
        exists = False
        assert client.get(url).status_code == 404
