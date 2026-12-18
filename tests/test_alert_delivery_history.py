from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api


def test_delivery_history_is_scoped_and_paginated(monkeypatch):
    workspace = uuid4()
    calls = []
    monkeypatch.setattr(api, "workspace_access", lambda *args, **kwargs: None)

    class Transaction:
        def execute(self, query, params):
            calls.append((query, params))
            return self

        def fetchall(self):
            return []

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api, "transaction", transaction)
    with TestClient(api.app) as client:
        assert client.get(f"/api/workspaces/{workspace}/alert-deliveries?offset=50").status_code == 200
        assert client.get(f"/api/workspaces/{workspace}/alert-deliveries?offset=-1").status_code == 422
    assert calls[0][1] == (workspace, 50)
    assert "d.workspace_id=%s" in calls[0][0] and "LIMIT 50 OFFSET %s" in calls[0][0]
