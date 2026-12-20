from contextlib import contextmanager
from uuid import uuid4

import iceberg_ledger.api as ledger_api
from fastapi.testclient import TestClient


def test_feedback_requires_session_origin_and_completed_run(monkeypatch):
    workspace, run, user = uuid4(), uuid4(), uuid4()
    monkeypatch.setenv("APP_ORIGIN", "http://testserver")
    calls = []
    monkeypatch.setattr(ledger_api, "workspace_access", lambda *args, **kwargs: calls.append(kwargs))
    monkeypatch.setattr(ledger_api, "user_for", lambda request: {"id": user})

    class Cursor:
        def fetchone(self):
            return {"status": "completed"}

    class Tx:
        def execute(self, sql, args):
            calls.append((sql, args))
            return Cursor()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Tx()

    monkeypatch.setattr(ledger_api, "transaction", transaction)
    with TestClient(ledger_api.app) as client:
        url = f"/api/workspaces/{workspace}/scans/{run}/feedback"
        assert client.put(url, json={"message": "Useful evidence for review"}).status_code == 403
        headers = {"Origin": "http://testserver"}
        assert client.put(url, headers=headers, json={"message": "short"}).status_code == 422
        assert client.put(url, headers=headers, json={"message": "Useful evidence for review", "rating": 6}).status_code == 422
        assert client.put(url, headers=headers, json={"message": "Useful evidence for review", "rating": 4}).status_code == 200
    assert calls[0] == {"allow_key": False}
    assert calls[-1][1][1:] == (workspace, run, user, 4, "Useful evidence for review", False)


def test_feedback_rejects_unfinished_run(monkeypatch):
    monkeypatch.setenv("APP_ORIGIN", "http://testserver")
    monkeypatch.setattr(ledger_api, "workspace_access", lambda *args, **kwargs: None)
    monkeypatch.setattr(ledger_api, "user_for", lambda request: {"id": uuid4()})

    class Tx:
        def execute(self, sql, args):
            return self

        def fetchone(self):
            return {"status": "running"}

    @contextmanager
    def transaction(scope):
        yield Tx()

    monkeypatch.setattr(ledger_api, "transaction", transaction)
    with TestClient(ledger_api.app) as client:
        response = client.put(f"/api/workspaces/{uuid4()}/scans/{uuid4()}/feedback",
                              headers={"Origin": "http://testserver"}, json={"message": "Useful evidence for review"})
    assert response.status_code == 404
