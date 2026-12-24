from contextlib import contextmanager
from uuid import uuid4

import pytest
from fastapi import HTTPException
from iceberg_ledger import api as api_module


def test_replayed_submission_does_not_charge_or_dispatch_twice(monkeypatch):
    workspace, key = uuid4(), uuid4()
    requests, charges, dispatches = {}, [], []
    inserted = []

    class Result:
        def __init__(self, row=None):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, params):
            if "SELECT request_hash,run_id" in query:
                return Result(requests.get(params[1]))
            if "INSERT INTO scan_requests" in query:
                requests[params[1]] = {"request_hash": params[2], "run_id": params[3]}
            if "INSERT INTO runs" in query:
                inserted.append(params)
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "charge_run", lambda *_: charges.append(1) or True)
    monkeypatch.setattr(api_module, "enforce_design_partner_scope", lambda *_: None)
    monkeypatch.setattr(api_module.run_scan, "apply_async", lambda **kw: dispatches.append(kw))
    first = api_module.enqueue(workspace, "live", None, {"scope": "a"}, None, key)
    second = api_module.enqueue(workspace, "live", None, {"scope": "a"}, None, key)
    assert first["id"] == second["id"]
    assert len(charges) == len(dispatches) == len(inserted) == 1
    with pytest.raises(HTTPException) as conflict:
        api_module.enqueue(workspace, "live", None, {"scope": "b"}, None, key)
    assert conflict.value.status_code == 409
    assert len(charges) == 1


def test_only_exact_official_sample_bundles_are_free_practice():
    from iceberg_ledger.demo import demo_bundle

    official = demo_bundle("polaris")
    assert api_module.is_official_sample_bundle(official)
    assert not api_module.is_official_sample_bundle(official + b"changed")
    assert not api_module.is_official_sample_bundle(b"not a sample")


def test_nonbillable_practice_run_dispatches_without_charging(monkeypatch):
    workspace = uuid4()
    queries, dispatches = [], []

    class Transaction:
        def execute(self, query, _params):
            queries.append(query)

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    def charge_must_not_run(*_args):
        raise AssertionError("official sample practice must not consume the plan allowance")

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "charge_run", charge_must_not_run)
    scopes = []
    monkeypatch.setattr(api_module, "enforce_design_partner_scope", lambda *args: scopes.append(args))
    monkeypatch.setattr(api_module.run_scan, "apply_async", lambda **kw: dispatches.append(kw))

    result = api_module.enqueue(workspace, "offline", b"sample", {}, None, billable=False)

    assert result["status"] == "queued"
    assert len(dispatches) == 1
    assert any("INSERT INTO telemetry" in query for query in queries)
    assert scopes == []
