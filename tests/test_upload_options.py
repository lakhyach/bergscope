from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module
from iceberg_ledger.demo import demo_bundle


def test_bundle_upload_preserves_validated_analysis_options(monkeypatch):
    workspace = uuid4()
    calls = []
    monkeypatch.setattr(api_module, "check_origin", lambda *_: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: None)
    monkeypatch.setattr(api_module, "rate", lambda *args, **kwargs: None)
    monkeypatch.setattr(api_module, "transaction", lambda *_: _Transaction())
    monkeypatch.setattr(api_module, "limits", lambda *_: (10, 25))
    monkeypatch.setattr(api_module, "enqueue", lambda *args, **kwargs: calls.append((args, kwargs)) or {"id": "run"})
    with TestClient(api_module.app) as client:
        url = f"/api/workspaces/{workspace}/scans/bundle"
        headers = {"content-type": "application/zip", "x-bergscope-analysis-options":
                   '{"rates":{"STANDARD":"0.04"},"rate_unit":"GB","minimum_age_hours":72}'}
        assert client.post(url, content=demo_bundle("clean"), headers=headers).status_code == 202
        assert calls[0][0][3]["minimum_age_hours"] == 72
        assert calls[0][0][3]["rate_unit"] == "GB"
        assert calls[0][1]["billable"] is False
        headers["x-bergscope-analysis-options"] = '{"minimum_age_hours":-1}'
        assert client.post(url, content=demo_bundle("clean"), headers=headers).status_code == 422
        assert len(calls) == 1


class _Transaction:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None
