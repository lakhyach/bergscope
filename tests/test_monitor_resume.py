from contextlib import contextmanager
from uuid import uuid4

import pytest
from fastapi import HTTPException
from iceberg_ledger import api


def test_resume_rechecks_limit_and_schedules_without_charging(monkeypatch):
    workspace, identity = uuid4(), uuid4()
    statements = []
    config = {"scope": {"bucket": "customer-lake", "prefix": "warehouse"},
              "role_arn": "arn:aws:iam::123456789012:role/ReadOnly"}

    class Result:
        def __init__(self, row):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, params=()):
            statements.append(query)
            if "SELECT config,enabled" in query:
                return Result({"config": config, "enabled": False})
            if "SELECT enabled" in query:
                return Result({"enabled": False})
            if "count(*)" in query:
                return Result({"n": 1})
            return Result(None)

    @contextmanager
    def transaction(_workspace):
        yield Transaction()

    monkeypatch.setattr(api, "transaction", transaction)
    monkeypatch.setattr(api, "check_origin", lambda _: None)
    monkeypatch.setattr(api, "workspace_access", lambda *args, **kwargs: "admin")
    monkeypatch.setattr(api, "require_live_connection", lambda *_: None)
    monkeypatch.setattr(api, "enforce_design_partner_scope", lambda *args, **kwargs: None)
    monkeypatch.setattr(api, "monitor_limit", lambda *_: 2)
    assert api.resume_monitor(workspace, identity, None) == {"enabled": True}
    assert any("UPDATE monitors SET enabled=true" in query for query in statements)
    statements.clear()
    monkeypatch.setattr(api, "monitor_limit", lambda *_: 1)
    with pytest.raises(HTTPException) as error:
        api.resume_monitor(workspace, identity, None)
    assert error.value.status_code == 402
    assert not any("UPDATE monitors" in query for query in statements)


def test_schedule_update_is_scoped_and_preserves_history(monkeypatch):
    workspace, identity = uuid4(), uuid4()
    calls = []

    class Result:
        def fetchone(self):
            return {"id": identity} if len(calls) == 1 else None

    class Transaction:
        def execute(self, query, params):
            calls.append((query, params))
            return Result()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api, "transaction", transaction)
    monkeypatch.setattr(api, "check_origin", lambda _: None)
    monkeypatch.setattr(api, "workspace_access", lambda *args, **kwargs: "admin")
    data = api.MonitorSchedule(name="Daily review", schedule_hours=12)
    assert api.update_monitor_schedule(workspace, identity, data, None) == {"updated": True}
    assert "workspace_id=%s AND id=%s" in calls[0][0]
    assert calls[0][1][-2:] == (workspace, identity)
    with pytest.raises(HTTPException) as error:
        api.update_monitor_schedule(workspace, identity, data, None)
    assert error.value.status_code == 404


def test_source_update_rejects_scope_change_before_cloud_access(monkeypatch):
    workspace, identity = uuid4(), uuid4()
    config = api.CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"})

    class Result:
        def fetchone(self):
            return {"config": {"scope": {"bucket": "customer-lake", "prefix": "other/"}}}

    class Transaction:
        def execute(self, *_args):
            return Result()

    @contextmanager
    def transaction(_scope):
        yield Transaction()

    monkeypatch.setattr(api, "transaction", transaction)
    monkeypatch.setattr(api, "check_origin", lambda _: None)
    monkeypatch.setattr(api, "workspace_access", lambda *args, **kwargs: "admin")
    monkeypatch.setattr(api, "require_live_connection", lambda *_: pytest.fail("unexpected cloud access"))
    with pytest.raises(HTTPException) as error:
        api.update_monitor_config(workspace, identity, config, None)
    assert error.value.status_code == 409
