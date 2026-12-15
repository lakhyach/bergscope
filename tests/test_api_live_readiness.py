from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def _install_readiness_stubs(monkeypatch, failed_checks):
    class Result:
        def fetchone(self):
            return None

    class Transaction:
        def execute(self, *_args, **_kwargs):
            return Result()

    @contextmanager
    def transaction(*_args):
        yield Transaction()

    monkeypatch.setattr(api_module, "check_origin", lambda _request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "admin")
    monkeypatch.setattr(api_module, "check_live_config", lambda *_args: None)
    monkeypatch.setattr(api_module, "rate", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "connection_preflight", lambda *_args: {
        "ok": False, "readOnly": True, "checks": failed_checks,
    })


def test_live_scan_rejects_failed_connection_before_enqueue_or_quota(monkeypatch):
    workspace = uuid4()
    failed_checks = [{"name": "Credentials", "status": "fail", "detail": "Hosted AWS identity unavailable."}]
    _install_readiness_stubs(monkeypatch, failed_checks)
    monkeypatch.setattr(api_module, "enqueue", lambda *_args: (_ for _ in ()).throw(
        AssertionError("a failed preflight must not charge or enqueue a scan")))

    with TestClient(api_module.app) as client:
        response = client.post(f"/api/workspaces/{workspace}/scans/live", json={
            "scope": {"bucket": "customer-lake", "prefix": "warehouse"},
            "role_arn": "arn:aws:iam::123456789012:role/BergscopeReadOnly",
        })

    assert response.status_code == 422
    assert response.json()["detail"]["message"].startswith("Read-only connection checks failed")
    assert response.json()["detail"]["checks"] == failed_checks


def test_monitor_rejects_failed_connection_before_creating_monitor(monkeypatch):
    workspace = uuid4()
    failed_checks = [{"name": "Credentials", "status": "fail", "detail": "Hosted AWS identity unavailable."}]
    _install_readiness_stubs(monkeypatch, failed_checks)

    with TestClient(api_module.app) as client:
        response = client.post(f"/api/workspaces/{workspace}/monitors", json={
            "name": "Warehouse review",
            "config": {
                "scope": {"bucket": "customer-lake", "prefix": "warehouse"},
                "role_arn": "arn:aws:iam::123456789012:role/BergscopeReadOnly",
            },
        })

    assert response.status_code == 422
    assert response.json()["detail"]["checks"] == failed_checks


def test_scan_activity_is_workspace_scoped_and_accepts_supported_ranges(monkeypatch):
    workspace = uuid4()
    requested = []

    class Result:
        def fetchall(self):
            return [{"day": "2026-12-15", "runs": 3}]

    class Transaction:
        def execute(self, query, params):
            requested.append(params)
            assert "FROM run_usage" in query
            return Result()

    @contextmanager
    def transaction(*_args):
        yield Transaction()

    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "member")
    monkeypatch.setattr(api_module, "transaction", transaction)

    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/scans/activity?days=30")

    assert response.status_code == 200
    assert response.json() == [{"day": "2026-12-15", "runs": 3}]
    assert requested == [(30, workspace, 30)]
