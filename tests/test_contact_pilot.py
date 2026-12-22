import pytest
from fastapi import HTTPException
from iceberg_ledger import api as api_module


def test_pilot_details_are_limited_to_pilot_requests(monkeypatch):
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    data = api_module.ContactSubmission(name="Ada", email="ada@example.com",
                                        topic="Product feedback", message="Please review this workflow.",
                                        pilot_question="storage")
    with pytest.raises(HTTPException) as error:
        api_module.contact(None, data)
    assert error.value.status_code == 422


def test_pilot_details_reach_contact_email(monkeypatch):
    monkeypatch.setattr(api_module, "check_origin", lambda request: None)
    monkeypatch.setattr(api_module, "rate", lambda *args, **kwargs: None)
    monkeypatch.setenv("RESEND_API_KEY", "test")
    monkeypatch.setenv("EMAIL_FROM", "test@example.com")
    sent = {}

    class Response:
        def raise_for_status(self):
            pass

    def send(url, **kwargs):
        sent.update(kwargs["json"])
        return Response()

    monkeypatch.setattr(api_module.httpx, "post", send)
    data = api_module.ContactSubmission(name="Ada", email="ada@example.com", topic="Design-partner pilot",
                                        message="We need a retention review.", pilot_question="deletion",
                                        pilot_access="offline", pilot_timing="month")
    assert api_module.contact(None, data) == {"accepted": True}
    assert "Pilot question: deletion" in sent["text"]
    assert "Capture preference: offline" in sent["text"]
    assert "Timing: month" in sent["text"]
