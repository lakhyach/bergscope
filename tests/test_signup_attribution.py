import pytest
from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module
from iceberg_ledger.api import Signup
from pydantic import ValidationError


def test_signup_accepts_only_known_campaign_sources():
    data = {"email": "test@example.com", "password": "long-password-test", "workspace": "Test", "legal_acceptance": True}
    assert Signup(**data).campaign_source is None
    assert Signup(**data, campaign_source="hn").campaign_source == "hn"
    with pytest.raises(ValidationError):
        Signup(**data, campaign_source="https://example.com/private")


def test_github_signup_campaign_cookie_is_bound_to_oauth_state(monkeypatch):
    monkeypatch.setenv("GITHUB_CLIENT_ID", "test-client")
    monkeypatch.setattr(api_module, "auth_rate", lambda request: None)
    with TestClient(api_module.app) as client:
        response = client.get("/api/auth/github", params={"signup": "true", "legal_acceptance": "true",
                              "campaign_source": "hn"}, follow_redirects=False)
        assert response.status_code == 303
        assert client.cookies["ledger_oauth_campaign"] == client.cookies["ledger_oauth_state"] + ":hn"
        client.get("/api/auth/github", params={"signup": "true", "legal_acceptance": "true",
                   "campaign_source": "unrecognized"}, follow_redirects=False)
        assert "ledger_oauth_campaign" not in client.cookies
