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
