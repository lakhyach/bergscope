from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api


def test_invoice_history_is_owner_scoped_and_paginated(monkeypatch):
    workspace = uuid4()
    accesses, queries = [], []
    monkeypatch.setattr(api, "workspace_access", lambda *args, **kwargs: accesses.append((args, kwargs)))

    class Transaction:
        def execute(self, query, params):
            queries.append((query, params))
            return self

        def fetchall(self):
            return [{"provider_invoice": str(i)} for i in range(51)]

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api, "transaction", transaction)
    with TestClient(api.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/billing/invoices?offset=50")
        assert response.status_code == 200
        assert len(response.json()["invoices"]) == 50
        assert response.json()["haveMore"] is True
        assert client.get(f"/api/workspaces/{workspace}/billing/invoices?offset=-1").status_code == 422
    assert accesses[0][0][1:] == (workspace, "owner")
    assert accesses[0][1] == {"allow_key": False}
    assert queries[0][1] == (workspace, 50)
    assert "WHERE workspace_id=%s" in queries[0][0]
