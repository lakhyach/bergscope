import csv
import io
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module
from iceberg_ledger.signing import key_from_env, sign


def test_workspace_comparison_checks_scope_and_signatures(monkeypatch):
    workspace, before, after = uuid4(), uuid4(), uuid4()
    key = key_from_env()
    payload = {"engine": "1", "scope": {"bucket": "lake"}, "coverageIssues": [],
               "policy": {"table": {"tableUuid": "one"}}, "summary": {"wastedBytes": 10}, "findings": []}
    now = datetime.now(UTC)
    rows = [{"id": before, "status": "completed", "created_at": now, "report": sign(payload, key)},
            {"id": after, "status": "completed", "created_at": now + timedelta(seconds=1),
             "report": sign({**payload, "summary": {"wastedBytes": 15},
                             "findings": [{"path": "=unsafe", "version": "1", "bytes": 5,
                                           "eligibleEstimate": True}]}, key)}]
    access = []
    monkeypatch.setattr(api_module, "workspace_access", lambda *a, **kw: access.append(kw))
    monkeypatch.setattr(api_module, "trusted_keys", lambda: [key.public_key().public_bytes_raw()])

    class Transaction:
        def execute(self, query, params):
            assert params == (workspace, before, after)
            return self

        def fetchall(self):
            return rows

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        url = f"/api/workspaces/{workspace}/compare?before={before}&after={after}"
        assert client.get(url).json()["delta"]["wastedBytes"] == 5
        summary = client.get(url + "&format=summary")
        assert summary.status_code == 200
        assert summary.json()["delta"]["wastedBytes"] == 5
        assert "findingChanges" not in summary.json()
        assert summary.json()["before"] == rows[0]["report"]["fingerprint"]
        export = client.get(url + "&format=csv")
        assert export.status_code == 200
        records = list(csv.DictReader(io.StringIO(export.text)))
        assert records[0]["path"] == "'=unsafe"
        assert records[0]["baseline_fingerprint"] == rows[0]["report"]["fingerprint"]
        assert records[0]["later_fingerprint"] == rows[1]["report"]["fingerprint"]
        rows[1]["report"]["fingerprint"] = "0" * 64
        assert client.get(url).status_code == 409
        assert client.get(url + "&format=summary").status_code == 409
        assert client.get(url + "&format=csv").status_code == 409
        rows.pop()
        assert client.get(url).status_code == 404
    assert all(item == {"api_scope": "scans:read"} for item in access)
