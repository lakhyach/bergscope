from uuid import uuid4

from iceberg_ledger import worker


def test_policy_changes_explains_retention_without_inventing_missing_tables():
    previous = {
        "catalog.db.orders": {"tableUuid": "1", "properties": {"history.expire.max-snapshot-age-ms": "100"},
                              "refs": {"main": {"type": "branch"}}},
        "catalog.db.missing": {"tableUuid": "2"},
    }
    current = {
        "catalog.db.orders": {"tableUuid": "1", "properties": {"history.expire.max-snapshot-age-ms": "200"},
                              "refs": {"main": {"type": "branch", "min-snapshots-to-keep": 3}}},
        "catalog.db.new": {"tableUuid": "3"},
    }
    changes = worker.policy_changes(previous, current)
    assert changes == [
        {"table": "catalog.db.orders", "field": "properties.history.expire.max-snapshot-age-ms",
         "before": "100", "after": "200"},
        {"table": "catalog.db.orders", "field": "refs.main", "before": {"type": "branch"},
         "after": {"type": "branch", "min-snapshots-to-keep": 3}},
    ]
    assert worker.policy_changes(current, current) == []


def test_policy_changes_identifies_replaced_table():
    assert worker.policy_changes({"table": {"tableUuid": "old"}}, {"table": {"tableUuid": "new"}}) == [
        {"table": "table", "field": "tableUuid", "before": "old", "after": "new"}
    ]


def test_monitor_alerts_group_by_monitor_and_notify_only_on_open(monkeypatch):
    workspace, monitor = uuid4(), uuid4()
    active = None
    events = {}
    deliveries = []
    updates = []

    class Result:
        def __init__(self, row=None):
            self.row = row

        def fetchone(self):
            return self.row

    class Transaction:
        def execute(self, query, params=()):
            nonlocal active
            updates.append((query, params))
            if "SELECT incident_id FROM alert_incident_events" in query:
                return Result({"incident_id": events[(params[0], params[1], params[2])]}
                              if (params[0], params[1], params[2]) in events else None)
            if "SELECT id FROM alert_incidents" in query:
                return Result({"id": active["id"]} if active else None)
            if "INSERT INTO alert_incidents" in query:
                active = {"id": params[0], "count": 1, "latest": params[4]}
            elif "UPDATE alert_incidents" in query and "occurrence_count=occurrence_count+1" in query:
                active["count"] += 1
                active["latest"] = params[0]
            elif "INSERT INTO alert_incident_events" in query:
                events[(params[0], params[2], params[3])] = params[1]
            return Result()

    tx = Transaction()
    monkeypatch.setattr(worker, "queue_alert_deliveries", lambda _tx, *args: deliveries.append(args))

    first_run, second_run = uuid4(), uuid4()
    assert worker.record_incident(tx, workspace, monitor, first_run, "storage_leak") is True
    assert worker.record_incident(tx, workspace, monitor, second_run, "storage_leak") is False
    assert worker.record_incident(tx, workspace, monitor, second_run, "storage_leak") is False

    assert active["count"] == 2
    assert active["latest"] == second_run
    assert deliveries == [(workspace, first_run, "storage_leak")]
    assert any("FOR UPDATE" in query and "alert_incidents" in query for query, _ in updates)


def test_monitor_alerts_keep_incident_open_on_incomplete_coverage(monkeypatch):
    workspace, monitor, run_id = uuid4(), uuid4(), uuid4()
    statements = []

    class Result:
        def fetchone(self):
            return {"last_policy": None}

    class Transaction:
        def execute(self, query, params=()):
            statements.append((query, params))
            return Result()

    monkeypatch.setattr(worker, "record_incident", lambda *_args: True)
    monkeypatch.setattr(worker, "queue_alert_deliveries", lambda *_args: None)

    worker.record_monitor(Transaction(), workspace, run_id, monitor, {
        "policy": {}, "coverageIssues": ["version listing incomplete"],
        "summary": {"wastedBytes": 0, "danglingReferences": []}, "proof": [],
    })

    assert not any("UPDATE alert_incidents SET status='resolved'" in query for query, _ in statements)


def test_pending_lifecycle_keeps_monitor_incidents_open(monkeypatch):
    statements = []
    incidents = []

    class Result:
        def fetchone(self):
            return {"last_policy": None}

    class Transaction:
        def execute(self, query, params=()):
            statements.append((query, params))
            return Result()

    monkeypatch.setattr(worker, "record_incident", lambda *args: incidents.append(args[-1]))
    worker.record_monitor(Transaction(), uuid4(), uuid4(), uuid4(), {
        "policy": {}, "coverageIssues": [], "options": {"lifecycle_pending": True},
        "summary": {"wastedBytes": 0, "danglingReferences": []}, "proof": [],
    })
    assert incidents == ["coverage"]
    assert not any("UPDATE alert_incidents SET status='resolved'" in query for query, _ in statements)
    assert not any("UPDATE monitors SET last_policy" in query for query, _ in statements)


def test_unavailable_or_unstable_lifecycle_context_is_coverage_and_cannot_resolve_incidents(monkeypatch):
    statements = []
    incidents = []

    class Result:
        def fetchone(self):
            return {"last_policy": {"orders": {"tableUuid": "stable"}}, "storage_alert_min_bytes": 0}

    class Transaction:
        def execute(self, query, params=()):
            statements.append((query, params))
            return Result()

    monkeypatch.setattr(worker, "record_incident", lambda *_args: incidents.append(_args[-1]))
    monkeypatch.setattr(worker, "queue_alert_deliveries", lambda *_args: None)
    contexts = [
        {"schema": "bergscope/lifecycle-context-v1", "inventoryCoverage": "complete",
         "observationsStable": True, "lifecycle": {"status": "unavailable"}},
        {"schema": "bergscope/lifecycle-context-v1", "inventoryCoverage": "incomplete",
         "observationsStable": False, "lifecycle": {"status": "present"}},
    ]

    for context in contexts:
        worker.record_monitor(Transaction(), uuid4(), uuid4(), uuid4(), {
            "policy": {"orders": {"tableUuid": "stable"}}, "coverageIssues": [],
            "options": {"lifecycle_pending": False}, "lifecycleContext": context,
            "summary": {"wastedBytes": 0, "danglingReferences": []},
            "danglingReferences": [], "proof": [],
        })

    assert incidents == ["coverage", "coverage"]
    assert not any("UPDATE alert_incidents SET status='resolved'" in query for query, _ in statements)
    assert not any("UPDATE monitors SET last_policy" in query for query, _ in statements)


def test_storage_threshold_only_suppresses_storage_alerts(monkeypatch):
    alerts = []
    statements = []

    class Result:
        def fetchone(self):
            return {"last_policy": None, "storage_alert_min_bytes": 100}

    class Transaction:
        def execute(self, query, params=()):
            statements.append((query, params))
            return Result()

    monkeypatch.setattr(worker, "record_incident", lambda *args: alerts.append(args[-1]))
    monkeypatch.setattr(worker, "queue_alert_deliveries", lambda *args: None)
    payload = {"policy": {}, "coverageIssues": ["incomplete"],
               "summary": {"wastedBytes": 99, "danglingReferences": 1}, "danglingReferences": ["s3://lake/missing"], "proof": []}
    worker.record_monitor(Transaction(), uuid4(), uuid4(), uuid4(), payload)
    assert alerts == ["coverage", "missing_referenced_object"]
    alerts.clear()
    payload["summary"]["wastedBytes"] = 100
    worker.record_monitor(Transaction(), uuid4(), uuid4(), uuid4(), payload)
    assert alerts == ["coverage", "storage_leak", "missing_referenced_object"]
    alerts.clear()
    statements.clear()
    payload["coverageIssues"] = []
    payload["summary"]["wastedBytes"] = 99
    worker.record_monitor(Transaction(), uuid4(), uuid4(), uuid4(), payload)
    resolution = next(params for query, params in statements if "UPDATE alert_incidents SET status='resolved'" in query)
    assert "storage_leak" in resolution[-1]
