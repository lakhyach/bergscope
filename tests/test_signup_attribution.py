import pytest
from iceberg_ledger.api import Signup
from pydantic import ValidationError


def test_signup_accepts_only_known_campaign_sources():
    data = {"email": "test@example.com", "password": "long-password-test", "workspace": "Test", "legal_acceptance": True}
    assert Signup(**data).campaign_source is None
    assert Signup(**data, campaign_source="hn").campaign_source == "hn"
    with pytest.raises(ValidationError):
        Signup(**data, campaign_source="https://example.com/private")
