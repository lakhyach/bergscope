from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_monitor_history_returns_only_completed_snapshots_in_workspace(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    expected = [{
        "id": uuid4(), "status": "completed", "created_at": "2026-12-14T10:00:00Z",
        "changed_at": "2026-12-14T10:01:00Z", "fingerprint": "a" * 64,
        "summary": {"wastedBytes": 0, "monthlyUsd": "0.00", "findings": 0,
                    "reachable": 2, "objects": 4, "versions": 4},
        "coverage_issues": [], "verdict": "Observed",
        "_scope": {"bucket": "lake", "prefix": "prod/"}, "_selection": None,
        "_source": "glue", "_selector": "workspace", "_options": {},
    }]
    executed = {}

    class Result:
        def fetchall(self):
            return expected

    class Transaction:
        def execute(self, query, params):
            executed["query"] = query
            executed["params"] = params
            return Result()

    @contextmanager
    def transaction(scope):
        executed["scope"] = scope
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda request, target, **kwargs: "member")

    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/monitors/{monitor}/history")

    assert response.status_code == 200
    assert response.json()[0]["fingerprint"] == "a" * 64
    assert response.json()[0]["coverage_issues"] == []
    assert response.json()[0]["comparison"] == {"status": "baseline"}
    assert "_scope" not in response.json()[0]
    assert executed["scope"] == workspace
    assert executed["params"] == (workspace, monitor)
    assert "r.workspace_id=%s AND r.monitor_id=%s" in executed["query"]
    assert "r.status='completed' AND r.report IS NOT NULL" in executed["query"]
    assert "ORDER BY r.changed_at DESC LIMIT 50" in executed["query"]


def test_monitor_history_computes_changes_only_between_matching_snapshots(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    scope = {"bucket": "lake", "prefix": "prod/"}
    config = {"rates": {"STANDARD": "0.023"}}
    rows = [
        {"id": uuid4(), "status": "completed", "created_at": "2026-12-14T12:00:00Z",
         "changed_at": "2026-12-14T12:01:00Z", "fingerprint": "b" * 64,
         "summary": {"wastedBytes": 2_000_000_000, "monthlyUsd": "0.04600000", "findings": 2,
                     "reachable": 3, "objects": 7, "versions": 8},
         "coverage_issues": [], "verdict": "Observed", "_scope": scope, "_selection": None,
         "_source": "glue", "_selector": "workspace", "_options": config},
        {"id": uuid4(), "status": "completed", "created_at": "2026-12-13T12:00:00Z",
         "changed_at": "2026-12-13T12:01:00Z", "fingerprint": "a" * 64,
         "summary": {"wastedBytes": 1_000_000_000, "monthlyUsd": "0.02300000", "findings": 1,
                     "reachable": 2, "objects": 5, "versions": 6},
         "coverage_issues": [], "verdict": "Observed", "_scope": scope, "_selection": None,
         "_source": "glue", "_selector": "workspace", "_options": config},
    ]

    class Result:
        def fetchall(self):
            return rows

    class Transaction:
        def execute(self, *_args):
            return Result()

    @contextmanager
    def transaction(_scope):
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "member")

    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/monitors/{monitor}/history")

    assert response.status_code == 200
    newer = response.json()[0]
    assert newer["comparison"] == {"status": "comparable", "delta": {
        "wastedBytes": 1_000_000_000, "objects": 2, "versions": 2, "reachable": 1,
        "findings": 1, "monthlyUsd": "0.02300000",
    }}
    assert response.json()[1]["comparison"] == {"status": "baseline"}


def test_monitor_history_suppresses_deltas_when_coverage_changes(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    common = {"_scope": {"bucket": "lake", "prefix": "prod/"}, "_selection": None,
              "_source": "glue", "_selector": "workspace", "_options": {}}
    rows = [
        {"id": uuid4(), "status": "completed", "created_at": "2026-12-14T12:00:00Z",
         "changed_at": "2026-12-14T12:01:00Z", "fingerprint": "b" * 64,
         "summary": {"wastedBytes": 2_000_000_000}, "coverage_issues": ["version access incomplete"],
         "verdict": "Inconclusive", **common},
        {"id": uuid4(), "status": "completed", "created_at": "2026-12-13T12:00:00Z",
         "changed_at": "2026-12-13T12:01:00Z", "fingerprint": "a" * 64,
         "summary": {"wastedBytes": 1_000_000_000}, "coverage_issues": [],
         "verdict": "Observed", **common},
    ]

    class Result:
        def fetchall(self):
            return rows

    class Transaction:
        def execute(self, *_args):
            return Result()

    @contextmanager
    def transaction(_scope):
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "member")

    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/monitors/{monitor}/history")

    assert response.status_code == 200
    assert response.json()[0]["comparison"] == {"status": "not_comparable"}
