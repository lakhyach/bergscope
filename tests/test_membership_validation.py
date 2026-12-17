import pytest
from pydantic import ValidationError

from iceberg_ledger.api import Membership


def test_invitation_email_normalized():
    assert Membership(email="  Team@Example.com ", role="member").email == "team@example.com"


@pytest.mark.parametrize("email", ["invalid", "a@", "a b@example.com"])
def test_invalid_invitation_email_rejected(email):
    with pytest.raises(ValidationError):
        Membership(email=email, role="member")
