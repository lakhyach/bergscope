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


def test_dashboard_summary_uses_workspace_aggregates(monkeypatch):
    workspace = uuid4()
    access = []
    queries = []

    class Result:
        def fetchone(self):
            return {
                "retained": 139,
                "completed": 129,
                "failed": 10,
                "practice_retained": 1,
                "practice_completed": 1,
                "practice_failed": 0,
            }

        def fetchall(self):
            return [{"day": "2026-12-15", "alerts": 125}]

    class Transaction:
        def execute(self, query, params):
            queries.append((query, params))
            return Result()

    @contextmanager
    def transaction(identity):
        assert identity == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "workspace_access",
                        lambda _request, identity, **kwargs: access.append((identity, kwargs["allow_key"])))
    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/dashboard/summary")
    assert response.status_code == 200
    assert response.json()["runs"]["retained"] == 139
    assert response.json()["runs"]["completed"] == 129
    assert response.json()["runs"]["failed"] == 10
    assert response.json()["runs"]["practice_retained"] == 1
    assert response.json()["runs"]["practice_completed"] == 1
    assert response.json()["runs"]["practice_failed"] == 0
    assert response.json()["alertActivity"][0]["alerts"] == 125
    assert access == [(workspace, False)]
    assert all(params == (workspace,) for _, params in queries)
    assert all("LIMIT" not in query for query, _ in queries[:-1])
    assert "report->'payload'->>'source' IS DISTINCT FROM 'Synthetic sandbox'" in queries[0][0]
    assert "AS practice_retained" in queries[0][0]
    assert "AS practice_failed" in queries[0][0]
    assert "status='failed'" in queries[0][0]
    assert "IS DISTINCT FROM 'Synthetic sandbox'" in queries[-1][0]
    assert response.json()["latestCustomerRun"]["retained"] == 139
