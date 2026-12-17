from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_monitor_history_offset_is_validated_and_scoped(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    params_seen = []

    class Transaction:
        def execute(self, query, params):
            params_seen.append(params)
            return self

        def fetchall(self):
            return []

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "member")
    with TestClient(api_module.app) as client:
        url = f"/api/workspaces/{workspace}/monitors/{monitor}/history"
        assert client.get(url + "?offset=50").json() == []
        assert client.get(url + "?offset=-1").status_code == 422
    assert params_seen == [(workspace, monitor, 50)]


def test_monitor_history_rejects_changed_table_identity(monkeypatch):
    rows = [{"id": uuid4(), "_engine": "0.1.2", "_tables": {"catalog.ns.table": identity},
             "coverage_issues": [], "summary": {"wastedBytes": 100}} for identity in ("new", "old")]

    class Transaction:
        def execute(self, query, *_args):
            assert "jsonb_object_agg" in query
            return type("Result", (), {"fetchall": lambda self: rows})()

    @contextmanager
    def transaction(_scope):
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "member")
    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{uuid4()}/monitors/{uuid4()}/history")
    assert response.json()[0]["comparison"] == {"status": "not_comparable"}
    assert "_tables" not in response.json()[0]


def test_monitor_history_returns_only_completed_snapshots_in_workspace(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    expected = [{
        "id": uuid4(), "status": "completed", "created_at": "2026-12-14T10:00:00Z",
        "changed_at": "2026-12-14T10:01:00Z", "fingerprint": "a" * 64,
        "summary": {"wastedBytes": 0, "monthlyUsd": "0.00", "findings": 0,
                    "reachable": 2, "objects": 4, "versions": 4},
        "coverage_issues": [], "verdict": "Observed",
        "_scope": {"bucket": "lake", "prefix": "prod/"}, "_selection": None,
        "_source": "glue", "_selector": "workspace", "_engine": "0.1.2", "_options": {},
    }]
    executed = {}

    class Result:
        def fetchall(self):
            return expected

    class Transaction:
        def execute(self, query, params):
            executed.setdefault("queries", []).append(query)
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
    assert executed["params"] == (workspace, monitor, 0)
    assert "r.workspace_id=%s AND r.monitor_id=%s" in executed["queries"][0]
    assert "r.status='completed' AND r.report IS NOT NULL" in executed["queries"][0]
    assert "ORDER BY r.changed_at DESC,r.id DESC LIMIT 51 OFFSET %s" in executed["queries"][0]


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
         "_source": "glue", "_selector": "workspace", "_engine": "0.1.2", "_options": config,
         "_tables": {"catalog.ns.table": "uuid"}},
        {"id": uuid4(), "status": "completed", "created_at": "2026-12-13T12:00:00Z",
         "changed_at": "2026-12-13T12:01:00Z", "fingerprint": "a" * 64,
         "summary": {"wastedBytes": 1_000_000_000, "monthlyUsd": "0.02300000", "findings": 1,
                     "reachable": 2, "objects": 5, "versions": 6},
         "coverage_issues": [], "verdict": "Observed", "_scope": scope, "_selection": None,
         "_source": "glue", "_selector": "workspace", "_engine": "0.1.2", "_options": config,
         "_tables": {"catalog.ns.table": "uuid"}},
    ]
    current_findings = [{"path": "s3://lake/prod/new.parquet", "version": "v2", "bytes": 200,
                         "latest": True, "storageClass": "STANDARD", "category": "unreferenced-file",
                         "eligibleEstimate": True, "monthlyUsd": "0.00000001"}]
    previous_findings = [{"path": "s3://lake/prod/old.parquet", "version": "v1", "bytes": 100,
                          "latest": True, "storageClass": "STANDARD", "category": "unreferenced-file",
                          "eligibleEstimate": True, "monthlyUsd": "0.00000001"}]
    detailed = [
        {"id": rows[0]["id"], "findings": current_findings, "finding_count": 1},
        {"id": rows[1]["id"], "findings": previous_findings, "finding_count": 1},
    ]

    class Transaction:
        def execute(self, query, *_args):
            return Result(detailed if "AS findings" in query else rows)

    class Result:
        def __init__(self, result):
            self.result = result

        def fetchall(self):
            return self.result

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
        "findingChanges": {"status": "available", "introducedCount": 1,
                            "noLongerFlaggedCount": 1, "changedCount": 0,
                            "introduced": [current_findings[0]], "noLongerFlagged": [previous_findings[0]],
                            "changed": []},
    }}
    assert response.json()[1]["comparison"] == {"status": "baseline"}


def test_monitor_history_suppresses_deltas_when_coverage_changes(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    common = {"_scope": {"bucket": "lake", "prefix": "prod/"}, "_selection": None,
              "_source": "glue", "_selector": "workspace", "_engine": "0.1.2", "_options": {}}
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


def test_monitor_history_suppresses_cross_engine_comparisons(monkeypatch):
    rows = [{"id": uuid4(), "_engine": version, "coverage_issues": [], "summary": {"wastedBytes": value}}
            for version, value in (("0.1.2", 100), ("0.1.1", 200))]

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
        response = client.get(f"/api/workspaces/{uuid4()}/monitors/{uuid4()}/history")
    assert response.status_code == 200
    assert response.json()[0]["comparison"] == {"status": "not_comparable"}
    assert "_engine" not in response.json()[0]


def test_monitor_history_suppresses_cost_delta_with_unpriced_bytes(monkeypatch):
    rows = [{"id": uuid4(), "_engine": "0.1.2", "_tables": {"table": "uuid"}, "coverage_issues": [],
             "summary": {"monthlyUsd": "2.00", "unpricedBytes": count}} for count in (100, 0)]

    class Result:
        def fetchall(self):
            return rows

    class Transaction:
        def execute(self, query, *_args):
            if "AS findings" in query:
                return type("Details", (), {"fetchall": lambda self: []})()
            return Result()

    @contextmanager
    def transaction(_scope):
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "member")
    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{uuid4()}/monitors/{uuid4()}/history")
    assert response.status_code == 200
    assert response.json()[0]["comparison"]["status"] == "comparable"
    assert "monthlyUsd" not in response.json()[0]["comparison"]["delta"]


def test_monitor_history_suppresses_deltas_even_when_same_coverage_gap_repeats(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    common = {"_scope": {"bucket": "lake", "prefix": "prod/"}, "_selection": None,
              "_source": "glue", "_selector": "workspace", "_engine": "0.1.2", "_options": {},
              "coverage_issues": ["Object-version inventory is incomplete"]}
    rows = [
        {"id": uuid4(), "status": "completed", "created_at": "2026-12-14T12:00:00Z",
         "changed_at": "2026-12-14T12:01:00Z", "fingerprint": "b" * 64,
         "summary": {"wastedBytes": 2_000_000_000}, "verdict": "Inconclusive", **common},
        {"id": uuid4(), "status": "completed", "created_at": "2026-12-13T12:00:00Z",
         "changed_at": "2026-12-13T12:01:00Z", "fingerprint": "a" * 64,
         "summary": {"wastedBytes": 1_000_000_000}, "verdict": "Inconclusive", **common},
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


def test_monitor_history_caps_object_detail_for_large_customer_reports(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    common = {"_scope": {"bucket": "lake", "prefix": "prod/"}, "_selection": None,
              "_source": "glue", "_selector": "workspace", "_engine": "0.1.2", "_options": {}, "coverage_issues": [], "_tables": {"table": "uuid"}}
    rows = [
        {"id": uuid4(), "status": "completed", "created_at": "2026-12-14T12:00:00Z",
         "changed_at": "2026-12-14T12:01:00Z", "fingerprint": "b" * 64,
         "summary": {"wastedBytes": 2_000_000_000}, "verdict": "Observed", **common},
        {"id": uuid4(), "status": "completed", "created_at": "2026-12-13T12:00:00Z",
         "changed_at": "2026-12-13T12:01:00Z", "fingerprint": "a" * 64,
         "summary": {"wastedBytes": 1_000_000_000}, "verdict": "Observed", **common},
    ]
    details = [{"id": row["id"], "findings": None, "finding_count": 5001} for row in rows]
    queries = []

    class Result:
        def __init__(self, result):
            self.result = result

        def fetchall(self):
            return self.result

    class Transaction:
        def execute(self, query, *_args):
            queries.append(query)
            return Result(details if "AS findings" in query else rows)

    @contextmanager
    def transaction(_scope):
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "member")

    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/monitors/{monitor}/history")

    assert response.status_code == 200
    newer = response.json()[0]
    assert newer["comparison"]["delta"]["findingChanges"] == {"status": "detail_limit"}
    assert "_findings" not in newer
    assert "<= 5000" in queries[1]


def test_monitor_history_export_is_signed_bounded_and_private(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    snapshots = [{"id": uuid4(), "status": "completed", "changed_at": "2026-12-14T10:00:00Z",
                  "fingerprint": "a" * 64, "coverage_issues": [], "comparison": {"status": "baseline"}}]
    monkeypatch.setattr(api_module, "monitor_history", lambda *_args: snapshots)

    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/monitors/{monitor}/history/export")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    assert f"bergscope-drift-{monitor}.json" in response.headers["content-disposition"]
    envelope = response.json()
    verified = api_module.verify(envelope)
    assert verified["valid"] is True
    payload = envelope["payload"]
    assert payload["schema"] == "bergscope.monitor-drift.v1"
    assert payload["workspaceId"] == str(workspace)
    assert payload["monitorId"] == str(monitor)
    assert payload["observations"][0]["id"] == str(snapshots[0]["id"])
    assert "not proof that an object was deleted or recovered" in payload["limitations"][2]
