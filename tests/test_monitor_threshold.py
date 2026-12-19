from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_monitor_threshold_requires_admin_and_valid_bounds(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    calls = []

    class Transaction:
        def execute(self, query, params):
            calls.append(params)
            return self

        def fetchone(self):
            return {"id": monitor}

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    access = []
    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: access.append((args[2], kwargs)))
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    with TestClient(api_module.app) as client:
        url = f"/api/workspaces/{workspace}/monitors/{monitor}/alert-threshold"
        assert client.put(url, json={"storage_alert_min_bytes": 100}).status_code == 200
        assert calls == [(100, workspace, monitor)]
        assert access == [("admin", {"allow_key": False})]
        assert client.put(url, json={"storage_alert_min_bytes": -1}).status_code == 422
        assert client.put(url, json={"storage_alert_min_bytes": 9007199254740992}).status_code == 422
