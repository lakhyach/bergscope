from contextlib import contextmanager
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api


def test_invitation_management_requires_owner_and_never_returns_tokens(monkeypatch):
    workspace = uuid4()
    checks, queries = [], []
    monkeypatch.setenv("APP_ORIGIN", "http://testserver")
    monkeypatch.setattr(api, "workspace_access", lambda *args, **kw: checks.append((args, kw)))

    class Result:
        rowcount = 1

        def fetchall(self):
            return [{"recipient": "a@example.com", "role": "member", "expires_at": "soon"}]

    class Transaction:
        def execute(self, query, params):
            queries.append((query, params))
            return Result()

    @contextmanager
    def transaction():
        yield Transaction()

    monkeypatch.setattr(api, "transaction", transaction)
    with TestClient(api.app) as client:
        path = f"/api/workspaces/{workspace}/invitations"
        assert client.get(path).json()[0]["recipient"] == "a@example.com"
        assert client.request("DELETE", path, headers={"Origin": "http://testserver"},
                              json={"email": "A@example.com"}).json() == {"revoked": True}
    assert all(args[2] == "owner" and kw["allow_key"] is False for args, kw in checks)
    assert "digest" not in queries[0][0]
    assert queries[1][1] == (workspace, "a@example.com")
