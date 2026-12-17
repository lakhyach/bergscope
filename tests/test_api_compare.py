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
               "policy": {"table": {"tableUuid": "one"}}, "summary": {"wastedBytes": 10}}
    now = datetime.now(UTC)
    rows = [{"id": before, "status": "completed", "created_at": now, "report": sign(payload, key)},
            {"id": after, "status": "completed", "created_at": now + timedelta(seconds=1),
             "report": sign({**payload, "summary": {"wastedBytes": 15}}, key)}]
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
        rows[1]["report"]["fingerprint"] = "0" * 64
        assert client.get(url).status_code == 409
        rows.pop()
        assert client.get(url).status_code == 404
    assert all(item == {"api_scope": "scans:read"} for item in access)
