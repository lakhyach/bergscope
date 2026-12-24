from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module
from iceberg_ledger.demo import demo_bundle


def test_failed_offline_retry_preserves_input_and_creates_new_run(monkeypatch):
    workspace, identity = uuid4(), uuid4()
    raw = demo_bundle("clean")
    calls = []
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: None)
    monkeypatch.setattr(api_module, "rate", lambda *args: None)

    class Result:
        def fetchone(self):
            return {"kind": "offline", "status": "failed", "bundle": raw, "config": {}}

    class Transaction:
        def execute(self, query, params):
            assert params == (workspace, identity)
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    def enqueue(scope, kind, data, config, bucket_scope, request_key=None, **kwargs):
        calls.append((scope, kind, data, config, bucket_scope, kwargs))
        return {"id": str(uuid4()), "status": "queued"}

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "enqueue", enqueue)
    with TestClient(api_module.app) as client:
        response = client.post(f"/api/workspaces/{workspace}/scans/{identity}/retry")
    assert response.status_code == 202
    assert calls[0][:4] == (workspace, "offline", raw, {})
    assert calls[0][4].bucket == "ledger-demo"
    assert calls[0][5]["billable"] is False


def test_retry_rejects_nonfailed_run(monkeypatch):
    workspace, identity = uuid4(), uuid4()
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: None)
    monkeypatch.setattr(api_module, "rate", lambda *args: None)

    class Transaction:
        def execute(self, query, params):
            return self

        def fetchone(self):
            return {"status": "completed"}

    @contextmanager
    def transaction(scope):
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        assert client.post(f"/api/workspaces/{workspace}/scans/{identity}/retry").status_code == 409
