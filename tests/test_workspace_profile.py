from contextlib import contextmanager
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module


def test_owner_can_rename_workspace_and_name_is_trimmed(monkeypatch):
    workspace = uuid4()
    access = []
    writes = []
    monkeypatch.setattr(api_module, "check_origin", lambda _request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: access.append((args, kwargs)))
    monkeypatch.setattr(api_module, "rate", lambda *args, **kwargs: None)

    class Result:
        def fetchone(self):
            return {"id": workspace, "name": "Lakehouse team"}

    class Transaction:
        def execute(self, query, params):
            writes.append((query, params))
            return Result()

    @contextmanager
    def transaction():
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    with TestClient(api_module.app) as client:
        response = client.put(f"/api/workspaces/{workspace}/profile", json={"name": "  Lakehouse team  "})

    assert response.status_code == 200
    assert response.json() == {"id": str(workspace), "name": "Lakehouse team"}
    assert writes[0][1] == ("Lakehouse team", workspace)
    assert access[0][0][1:] == (workspace, "owner")
    assert access[0][1] == {"allow_key": False}


def test_workspace_rename_rejects_blank_or_too_short_names(monkeypatch):
    monkeypatch.setattr(api_module, "check_origin", lambda _request: None)
    with TestClient(api_module.app) as client:
        blank = client.put(f"/api/workspaces/{uuid4()}/profile", json={"name": "  "})
        short = client.put(f"/api/workspaces/{uuid4()}/profile", json={"name": "x"})

    assert blank.status_code == 422
    assert short.status_code == 422


def test_workspace_rename_requires_owner_session(monkeypatch):
    workspace = uuid4()
    monkeypatch.setattr(api_module, "check_origin", lambda _request: None)

    def deny_member(*_args, **_kwargs):
        raise HTTPException(403, "This action requires a workspace owner")

    monkeypatch.setattr(api_module, "workspace_access", deny_member)
    with TestClient(api_module.app) as client:
        response = client.put(f"/api/workspaces/{workspace}/profile", json={"name": "Lakehouse team"})

    assert response.status_code == 403
