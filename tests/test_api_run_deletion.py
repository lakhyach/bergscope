from contextlib import contextmanager
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_deletion_impact_is_admin_scoped_and_reports_linked_records(monkeypatch):
    workspace, run_id = uuid4(), uuid4()
    access = []
    queries = []
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kw: access.append((args[1:], kw)))

    class Result:
        def fetchone(self):
            return {"status": "completed", "public_receipt": True, "review": True, "alerts": 2,
                    "incidents": 1, "monitor_run": True, "protected": True}

    class Transaction:
        def execute(self, query, params):
            queries.append((query, params))
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/scans/{run_id}/deletion-impact")
    assert response.json() == {"deletable": False, "protected_incident_history": True, "public_receipt": True, "review": True,
                               "alerts": 2, "incidents": 1, "monitor_run": True}
    assert access == [((workspace, "admin"), {"allow_key": False})]
    assert queries[0][1] == (workspace, run_id)
    assert "i.workspace_id=r.workspace_id" in queries[0][0] and "i.latest_run_id=r.id" in queries[0][0]


@pytest.mark.parametrize("status", ["completed", "failed"])
@pytest.mark.parametrize("has_receipt", [False, True])
def test_admin_can_delete_terminal_run_and_is_told_if_public_receipt_remains(monkeypatch, status, has_receipt):
    workspace, run_id = uuid4(), uuid4()
    calls = []

    class Result:
        def __init__(self, row):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, _params):
            calls.append(query)
            if "SELECT status,report" in query:
                return Result({"status": status, "fingerprint": "f" * 64})
            if "SELECT EXISTS" in query:
                return Result({"registered": has_receipt, "protected": False})
            return Result(None)

    @contextmanager
    def transaction(*_args):
        yield Transaction()

    access = []
    monkeypatch.setattr(api_module, "check_origin", lambda _request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: access.append(kwargs) or "admin")
    monkeypatch.setattr(api_module, "rate", lambda *_args: None)
    monkeypatch.setattr(api_module, "transaction", transaction)

    with TestClient(api_module.app) as client:
        response = client.delete(f"/api/workspaces/{workspace}/scans/{run_id}")

    assert response.status_code == 200
    assert response.json() == {"deleted": True, "public_receipt_remains": has_receipt}
    assert access == [{"allow_key": False}]
    assert any(query.startswith("DELETE FROM runs") for query in calls)


@pytest.mark.parametrize("status", ["queued", "running"])
def test_active_run_cannot_be_deleted(monkeypatch, status):
    workspace, run_id = uuid4(), uuid4()
    deleted = []

    class Result:
        def fetchone(self):
            return {"status": status, "fingerprint": None}

    class Transaction:
        def execute(self, query, _params):
            if query.startswith("DELETE FROM runs"):
                deleted.append(True)
            return Result()

    @contextmanager
    def transaction(*_args):
        yield Transaction()

    monkeypatch.setattr(api_module, "check_origin", lambda _request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "admin")
    monkeypatch.setattr(api_module, "rate", lambda *_args: None)
    monkeypatch.setattr(api_module, "transaction", transaction)

    with TestClient(api_module.app) as client:
        response = client.delete(f"/api/workspaces/{workspace}/scans/{run_id}")

    assert response.status_code == 409
    assert not deleted


def test_delete_protects_incident_with_other_evidence(monkeypatch):
    workspace, run_id = uuid4(), uuid4()
    queries = []

    class Result:
        def __init__(self, row):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, _params):
            queries.append(query)
            if "SELECT status,report" in query:
                return Result({"status": "completed", "fingerprint": None})
            return Result({"protected": True})

    @contextmanager
    def transaction(*_args):
        yield Transaction()

    monkeypatch.setattr(api_module, "check_origin", lambda *_args: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "admin")
    monkeypatch.setattr(api_module, "rate", lambda *_args: None)
    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.delete(f"/api/workspaces/{workspace}/scans/{run_id}")
    assert response.status_code == 409
    assert not any(query.startswith("DELETE FROM runs") for query in queries)
