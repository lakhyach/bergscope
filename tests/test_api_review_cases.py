from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module
from iceberg_ledger.signing import sign


def _common(monkeypatch, role, actor):
    access = {}
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda request, workspace, required="member", allow_key=True, api_scope=None:
                        access.update(required=required, allow_key=allow_key) or role)
    monkeypatch.setattr(api_module, "user_for", lambda request: {"id": actor})
    monkeypatch.setattr(api_module, "rate", lambda *args, **kwargs: None)
    monkeypatch.setattr(api_module, "verify", lambda report: {"valid": True})
    return access


def test_review_queue_scopes_assignee_and_pagination(monkeypatch):
    workspace, actor = uuid4(), uuid4()
    queries = []
    monkeypatch.setattr(api_module, "workspace_access", lambda request, target, **kw: target == workspace)
    monkeypatch.setattr(api_module, "user_for", lambda request: {"id": actor})

    class Result:
        def fetchall(self):
            return []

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
        assert client.get(f"/api/workspaces/{workspace}/review-queue?mine=true&offset=100").status_code == 200
        assert client.get(f"/api/workspaces/{workspace}/review-queue?offset=-1").status_code == 422
        assert client.get(f"/api/workspaces/{workspace}/review-queue?mine=false&unassigned=true").status_code == 200
        assert client.get(f"/api/workspaces/{workspace}/review-queue?mine=true&unassigned=true").status_code == 422
        assert client.get(f"/api/workspaces/{workspace}/review-queue?mine=false&status=approved").status_code == 200
        assert client.get(f"/api/workspaces/{workspace}/review-queue?status=invalid").status_code == 422
        assert client.get(f"/api/workspaces/{workspace}/review-queue?inactive_hours=72").status_code == 200
        assert client.get(f"/api/workspaces/{workspace}/review-queue?inactive_hours=-1").status_code == 422
    assert queries[0][1] == (workspace, "pending_work", "pending_work", "pending_work", True, actor, False, 0, 0, 100)
    assert queries[1][1] == (workspace, "pending_work", "pending_work", "pending_work", False, actor, True, 0, 0, 0)
    assert queries[2][1] == (workspace, "approved", "approved", "approved", False, actor, False, 0, 0, 0)
    assert queries[3][1][-3:] == (72, 72, 0)
    assert "c.assigned_to IS NULL" in queries[1][0]
    assert "c.workspace_id=%s" in queries[0][0] and "c.assigned_to=%s" in queries[0][0]


def test_stale_review_decision_is_rejected(monkeypatch):
    workspace, run_id, actor = uuid4(), uuid4(), uuid4()
    _common(monkeypatch, "admin", actor)
    fingerprint = "a" * 64
    updated = datetime(2026, 12, 17, 9, tzinfo=UTC)
    queries = []

    class Result:
        def __init__(self, row):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, params):
            queries.append(query)
            if "SELECT status,report FROM runs" in query:
                return Result({"status": "completed", "report": {"fingerprint": fingerprint}})
            return Result({"id": uuid4(), "status": "pending", "report_fingerprint": fingerprint,
                           "assigned_to": actor, "updated_at": updated})

    @contextmanager
    def transaction(scope):
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.post(f"/api/workspaces/{workspace}/scans/{run_id}/reviews", json={
            "action": "approve", "expected_updated_at": "2026-12-17T08:00:00Z",
        })
    assert response.status_code == 409
    assert not any("UPDATE review_cases" in query or "INSERT INTO review_events" in query for query in queries)


def test_review_case_open_is_tied_to_completed_report_fingerprint(monkeypatch):
    workspace, run_id, actor = uuid4(), uuid4(), uuid4()
    fingerprint = "a" * 64
    report = {"fingerprint": fingerprint}
    executed = []
    access = _common(monkeypatch, "owner", actor)

    class Result:
        def __init__(self, row=None):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, params):
            executed.append((query, params))
            if "SELECT status,report FROM runs" in query:
                return Result({"status": "completed", "report": report})
            if "FROM review_cases" in query and "SELECT id,status" in query:
                return Result(None)
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.post(
            f"/api/workspaces/{workspace}/scans/{run_id}/reviews",
            json={"action": "open", "note": "Quarterly deletion review"},
        )

    assert response.status_code == 200
    assert response.json()["report_fingerprint"] == fingerprint
    assert response.json()["event"] == "opened"
    assert access == {"required": "member", "allow_key": False}
    case_insert = next(params for query, params in executed if "INSERT INTO review_cases" in query)
    event_insert = next(params for query, params in executed if "INSERT INTO review_events" in query)
    assert case_insert == (workspace, run_id, UUID(response.json()["case_id"]), fingerprint, None, actor)
    assert event_insert[3:8] == (actor, "opened", "Quarterly deletion review", None, fingerprint)


def test_assigned_reviewer_must_give_reason_for_requesting_more_evidence(monkeypatch):
    workspace, run_id, actor, case_id = uuid4(), uuid4(), uuid4(), uuid4()
    fingerprint = "b" * 64
    access = _common(monkeypatch, "member", actor)
    executed = []

    class Result:
        def __init__(self, row=None):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, params):
            executed.append((query, params))
            if "SELECT status,report FROM runs" in query:
                return Result({"status": "completed", "report": {"fingerprint": fingerprint}})
            if "FROM review_cases" in query and "SELECT id,status" in query:
                return Result({"id": case_id, "status": "pending", "report_fingerprint": fingerprint,
                               "assigned_to": actor})
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        invalid = client.post(
            f"/api/workspaces/{workspace}/scans/{run_id}/reviews",
            json={"action": "request_evidence", "note": "  "},
        )
        response = client.post(
            f"/api/workspaces/{workspace}/scans/{run_id}/reviews",
            json={"action": "request_evidence", "note": "List uncovered metadata files"},
        )

    assert invalid.status_code == 422
    assert response.status_code == 200
    assert response.json()["event"] == "request_evidence"
    assert access == {"required": "member", "allow_key": False}
    update = next((query, params) for query, params in executed if "UPDATE review_cases SET status=%s" in query)
    assert update[1][0] == "more_evidence"
    event = next(params for query, params in executed if "INSERT INTO review_events" in query)
    assert event[3:8] == (actor, "request_evidence", "List uncovered metadata files", None, fingerprint)


@pytest.mark.parametrize(("action", "status"), [("approve", "approved"), ("reject", "rejected")])
def test_review_decisions_use_database_and_verifier_event_names(monkeypatch, action, status):
    workspace, run_id, actor = uuid4(), uuid4(), uuid4()
    fingerprint = "b" * 64
    _common(monkeypatch, "admin", actor)
    executed = []

    class Result:
        def __init__(self, row=None):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, params):
            executed.append((query, params))
            if "SELECT status,report FROM runs" in query:
                return Result({"status": "completed", "report": {"fingerprint": fingerprint}})
            if "SELECT id,status" in query:
                return Result({"id": uuid4(), "status": "pending", "report_fingerprint": fingerprint,
                               "assigned_to": actor})
            if "INSERT INTO review_events" in query:
                assert params[4] in {"opened", "assigned", "approved", "rejected", "request_evidence", "reopened"}
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.post(f"/api/workspaces/{workspace}/scans/{run_id}/reviews",
                               json={"action": action, "note": "Reviewed source evidence"})
    assert response.status_code == 200
    assert response.json()["event"] == status
    event = next(params for query, params in executed if "INSERT INTO review_events" in query)
    assert event[4] == status


def test_review_export_includes_only_matching_fingerprint_and_is_private(monkeypatch):
    workspace, run_id, case_id = uuid4(), uuid4(), uuid4()
    fingerprint = "c" * 64
    report = {"fingerprint": fingerprint, "payload": {"verdict": "review"}}
    _common(monkeypatch, "member", uuid4())

    class Result:
        def __init__(self, row=None, rows=None):
            self.row = row
            self.rows = rows or []

        def fetchone(self):
            return self.row

        def fetchall(self):
            return self.rows

    class Transaction:
        def execute(self, query, params):
            if "SELECT status,report FROM runs" in query:
                return Result({"status": "completed", "report": report})
            if "FROM review_cases" in query:
                return Result({"id": case_id, "run_id": run_id, "status": "approved",
                               "report_fingerprint": fingerprint, "assigned_to": None,
                               "opened_by": None, "created_at": "2026-12-14T00:00:00Z",
                               "updated_at": "2026-12-14T00:01:00Z"})
            return Result(rows=[{"id": uuid4(), "actor_id": uuid4(), "event_type": "approved",
                                 "note": "Reviewed scope", "assigned_to": None,
                                 "report_fingerprint": fingerprint, "created_at": "2026-12-14T00:01:00Z"}])

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.get(f"/api/workspaces/{workspace}/scans/{run_id}/reviews/export")

    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    assert f"bergscope-review-{run_id}.json" in response.headers["content-disposition"]
    packet = response.json()
    assert packet["schema_version"] == "1.1"
    assert api_module.verify_review_packet(packet)["reviewHistoryAuthenticated"] is True
    assert packet["report"]["fingerprint"] == fingerprint
    assert packet["review"]["case"]["status"] == "approved"
    assert packet["review"]["events"][0]["report_fingerprint"] == fingerprint


def test_public_verifier_accepts_review_packet_and_discloses_unsigned_history(monkeypatch):
    monkeypatch.setattr(api_module, "rate", lambda *args, **kwargs: None)
    monkeypatch.setattr(api_module, "trusted_keys", list)
    key = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    report = sign({"verdict": "review"}, key, datetime(2026, 12, 15, 12, tzinfo=UTC))
    fingerprint = report["fingerprint"]
    packet = {
        "schema_version": "1.0",
        "generated_at": "2026-12-15T12:05:00+00:00",
        "report": report,
        "review": {
            "case": {"status": "approved", "report_fingerprint": fingerprint},
            "events": [{"event_type": "approved", "report_fingerprint": fingerprint, "note": "Reviewed"}],
        },
    }

    with TestClient(api_module.app) as client:
        response = client.post("/api/verify", json=packet)

    assert response.status_code == 200
    result = response.json()
    assert result["valid"] is True
    assert result["reviewPacketConsistent"] is True
    assert result["reviewHistoryAuthenticated"] is False
