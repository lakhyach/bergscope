from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from botocore.exceptions import EndpointConnectionError, NoCredentialsError, ReadTimeoutError
from iceberg_ledger import worker


@pytest.mark.parametrize(("issues", "pending", "complete"), [
    ([], False, True), (["missing metadata"], False, False), ([], True, False),
])
def test_coverage_complete_is_distinct_from_finished_analysis(issues, pending, complete):
    assert worker.coverage_complete({"coverageIssues": issues, "options": {"lifecycle_pending": pending}}) is complete


def test_unavailable_or_unstable_live_lifecycle_context_does_not_clear_monitor_incidents():
    payload = {"coverageIssues": [], "options": {"lifecycle_pending": False}, "lifecycleContext": {
        "schema": "bergscope/lifecycle-context-v1",
        "inventoryCoverage": "complete", "observationsStable": True,
        "lifecycle": {"status": "present"},
    }}
    assert worker.coverage_complete(payload)
    payload["lifecycleContext"]["lifecycle"]["status"] = "unavailable"
    assert not worker.coverage_complete(payload)
    payload["lifecycleContext"]["lifecycle"]["status"] = "present"
    payload["lifecycleContext"]["observationsStable"] = False
    assert not worker.coverage_complete(payload)


def test_malformed_live_lifecycle_context_is_not_complete():
    payload = {"coverageIssues": [], "options": {}, "lifecycleContext": {
        "schema": "bergscope/lifecycle-context-v1", "inventoryCoverage": "complete",
        "observationsStable": True, "lifecycle": None,
    }}
    assert not worker.coverage_complete(payload)


def test_recover_reports_scope_block_without_charging_or_dispatch(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    statements, incidents = [], []
    config = {"scope": {"bucket": "lake", "prefix": "other/"}}

    class Result:
        def __init__(self, rows=()):
            self.rows = list(rows)

        def fetchall(self):
            return self.rows

    class Transaction:
        def execute(self, query, params=()):
            statements.append((query, params))
            if "UPDATE monitors SET next_run" in query:
                return Result([{"id": monitor, "config": config, "next_run": datetime.now(UTC)}])
            return Result()

    @contextmanager
    def transaction(*_args):
        yield Transaction()

    def blocked(*_args, **_kwargs):
        raise worker.PlanScopeExceeded("Confirm the prefix first.")

    monkeypatch.setattr(worker, "transaction", transaction)
    monkeypatch.setattr(worker, "enforce_design_partner_scope", blocked)
    monkeypatch.setattr(worker, "charge_run", lambda *_: pytest.fail("must not charge"))
    monkeypatch.setattr(worker, "record_incident", lambda *args: incidents.append(args))
    worker.recover_workspace(workspace)
    run = next(params for query, params in statements if "INSERT INTO runs" in query)
    alert = next(params for query, params in statements if "INSERT INTO alerts" in query)
    assert run[0] == workspace and run[2] == monitor
    assert run[-1] == "Confirm the prefix first."
    assert alert[1] == run[1]
    assert alert[2].obj["reason"] == "plan_scope_mismatch"
    assert len(incidents) == 1
    assert incidents[0][1:] == (workspace, monitor, run[1], "plan_limit")


def test_recover_records_plan_limited_monitor_without_queueing(monkeypatch):
    workspace, monitor_id = uuid4(), uuid4()
    retry_at = datetime(2026, 12, 15, 12, tzinfo=UTC)
    config = {"scope": {"bucket": "lake", "prefix": "warehouse/"}}
    executed = []

    class Result:
        def __init__(self, rows=()):
            self.rows = list(rows)

        def fetchall(self):
            return self.rows

        def fetchone(self):
            return self.rows[0] if self.rows else None

    class Transaction:
        def execute(self, query, params=()):
            executed.append((query, params))
            if "SELECT id FROM workspaces" in query:
                return Result([{"id": workspace}])
            if "UPDATE monitors SET next_run" in query:
                return Result([{"id": monitor_id, "config": config, "next_run": retry_at}])
            return Result()

    tx = Transaction()

    @contextmanager
    def transaction(*args):
        yield tx

    queued = []
    heartbeat = {}

    class RedisClient:
        def setex(self, key, ttl, value):
            heartbeat.update(key=key, ttl=ttl, value=value)

    monkeypatch.setattr(worker, "transaction", transaction)
    monkeypatch.setattr(worker, "charge_run", lambda *_: False)
    monkeypatch.setattr(worker, "enforce_design_partner_scope", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(worker.run_scan, "delay", lambda *args: queued.append(args))
    monkeypatch.setattr(worker.redis.Redis, "from_url", lambda *args, **_kwargs: RedisClient())

    worker.recover.run()

    run_insert = next((params for query, params in executed if "INSERT INTO runs" in query), None)
    alert_insert = next((params for query, params in executed if "INSERT INTO alerts" in query), None)
    assert run_insert is not None
    assert "'failed'" in next(query for query, _ in executed if "INSERT INTO runs" in query)
    assert run_insert[0] == workspace
    assert run_insert[2] == monitor_id
    assert "not run because the monthly scan allowance is exhausted" in run_insert[-1]
    assert retry_at.isoformat() in run_insert[-1]
    assert alert_insert[0] == workspace
    assert alert_insert[1] == run_insert[1]
    assert getattr(alert_insert[2], "obj", {}).get("reason") == "monthly_run_allowance_reached"
    assert queued == []
    assert heartbeat == {"key": worker.WORKER_HEARTBEAT_KEY, "ttl": 120, "value": "ok"}


def test_recover_continues_after_one_workspace_fails(monkeypatch):
    failing_workspace, healthy_workspace = uuid4(), uuid4()
    processed = []

    class Result:
        def __init__(self, rows=()):
            self.rows = list(rows)

        def fetchall(self):
            return self.rows

    class GlobalTransaction:
        def execute(self, query, params=()):
            if "SELECT id FROM workspaces" in query:
                return Result([{"id": failing_workspace}, {"id": healthy_workspace}])
            return Result()

    class WorkspaceTransaction:
        def __init__(self, workspace):
            self.workspace = workspace

        def __enter__(self):
            if self.workspace == failing_workspace:
                raise RuntimeError("workspace unavailable")
            processed.append(self.workspace)
            return self

        def execute(self, _query, _params=()):
            return Result()

        def __exit__(self, *_args):
            return False

    @contextmanager
    def transaction(workspace=None):
        if workspace is None:
            yield GlobalTransaction()
        else:
            with WorkspaceTransaction(workspace) as tx:
                yield tx

    heartbeat = {}

    class RedisClient:
        def setex(self, key, ttl, value):
            heartbeat.update(key=key, ttl=ttl, value=value)

    monkeypatch.setattr(worker, "transaction", transaction)
    monkeypatch.setattr(worker.redis.Redis, "from_url", lambda *_args, **_kwargs: RedisClient())

    result = worker.recover.run()

    assert result == {"workspaces": 2, "recovery_failures": 1}
    assert processed == [healthy_workspace]
    assert heartbeat == {"key": worker.WORKER_HEARTBEAT_KEY, "ttl": 120, "value": "degraded:1"}


def test_live_scan_fails_fast_when_hosted_aws_identity_is_missing(monkeypatch):
    workspace, run_id = uuid4(), uuid4()
    statements = []

    class Result:
        rowcount = 1

        def fetchone(self):
            return {
                "kind": "live",
                "bundle": None,
                "config": {"scope": {"bucket": "lake", "prefix": "warehouse/"}},
                "monitor_id": None,
            }

    class Transaction:
        def execute(self, query, params=()):
            statements.append((query, params))
            return Result()

    @contextmanager
    def transaction(*_args):
        yield Transaction()

    def no_credentials(*_args):
        raise NoCredentialsError()

    def retry_was_called(*_args, **_kwargs):
        raise AssertionError("a missing hosted identity must not be retried")

    monkeypatch.setattr(worker, "transaction", transaction)
    monkeypatch.setattr(worker, "captured", no_credentials)
    monkeypatch.setattr(worker.run_scan, "retry", retry_was_called)

    worker.run_scan.run(str(workspace), str(run_id))

    failed_update = next((query, params) for query, params in statements if "SET status='failed'" in query)
    assert failed_update[1][0].startswith("Bergscope could not authenticate to AWS STS")
    assert "hosted AWS identity" in failed_update[1][0]
    assert "NoCredentialsError" not in failed_update[1][0]


@pytest.mark.parametrize("failure", [Exception("temporary"), TimeoutError(),
                                    EndpointConnectionError(endpoint_url="https://example.test"),
                                    ReadTimeoutError(endpoint_url="https://example.test")])
def test_transient_scan_failure_persists_backoff_and_exhausts_retries(monkeypatch, failure):
    workspace, run_id = uuid4(), uuid4()
    executed = []
    count = 0
    config = {"scope": {"bucket": "lake", "prefix": "warehouse/"}}

    class Result:
        rowcount = 1

        def fetchone(self):
            return {"kind": "live", "bundle": None, "config": config, "monitor_id": None,
                    "retry_count": count}

    class Transaction:
        def execute(self, query, params=()):
            executed.append((query, params))
            return Result()

    @contextmanager
    def transaction(*_args):
        yield Transaction()

    class Configuration:
        options = None

    monkeypatch.setattr(worker, "transaction", transaction)
    monkeypatch.setattr(worker.CaptureConfig, "model_validate", lambda _: Configuration())
    monkeypatch.setattr(worker, "captured", lambda *_: (_ for _ in ()).throw(failure))
    worker.run_scan.run(str(workspace), str(run_id))
    assert any("retry_after=now()" in query and params[0] == 15 for query, params in executed)
    assert "retry_after<=now()" in executed[0][0]
    executed.clear()
    count = 2
    worker.run_scan.run(str(workspace), str(run_id))
    assert any("SET status='failed'" in query for query, _ in executed)
    assert not any("retry_count=retry_count+1" in query for query, _ in executed)
