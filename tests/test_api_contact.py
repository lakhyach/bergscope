import iceberg_ledger.api as ledger_api
from fastapi.testclient import TestClient


class ResendResponse:
    def raise_for_status(self):
        return None


def payload(**updates):
    value = {
        "name": "A Data Engineer",
        "email": "engineer@example.com",
        "company": "Example Data",
        "topic": "Iceberg storage review",
        "message": "We need to understand old object versions under one Iceberg table prefix.",
        "website": "",
    }
    value.update(updates)
    return value


def test_contact_form_delivers_to_bergscope_support(monkeypatch):
    monkeypatch.setenv("APP_ORIGIN", "http://testserver")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("EMAIL_FROM", "Bergscope <hello@bergscope.com>")
    monkeypatch.setattr(ledger_api, "rate", lambda *args, **kwargs: None)
    captured = {}

    def send(url, **kwargs):
        captured.update(url=url, **kwargs)
        return ResendResponse()

    monkeypatch.setattr(ledger_api.httpx, "post", send)
    with TestClient(ledger_api.app) as client:
        response = client.post("/api/contact", headers={"Origin": "http://testserver"}, json=payload())
    assert response.status_code == 202
    assert response.json() == {"accepted": True}
    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["headers"]["Authorization"] == "Bearer re_test_key"
    assert captured["json"]["to"] == ["hello@bergscope.com"]
    assert captured["json"]["reply_to"] == "engineer@example.com"
    assert "old object versions" in captured["json"]["text"]


def test_contact_form_rejects_invalid_origin_and_empty_message(monkeypatch):
    monkeypatch.setenv("APP_ORIGIN", "http://testserver")
    with TestClient(ledger_api.app) as client:
        invalid_origin = client.post("/api/contact", headers={"Origin": "https://attacker.example"}, json=payload())
        invalid_message = client.post("/api/contact", headers={"Origin": "http://testserver"}, json=payload(message="              "))
    assert invalid_origin.status_code == 403
    assert invalid_message.status_code == 422


def test_contact_form_honeypot_is_accepted_without_delivery(monkeypatch):
    monkeypatch.setenv("APP_ORIGIN", "http://testserver")
    monkeypatch.setattr(ledger_api, "rate", lambda *args, **kwargs: None)
    monkeypatch.setattr(ledger_api.httpx, "post", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("should not send")))
    with TestClient(ledger_api.app) as client:
        response = client.post("/api/contact", headers={"Origin": "http://testserver"}, json=payload(website="spam"))
    assert response.status_code == 202
    assert response.json() == {"accepted": True}


def test_contact_campaign_source_is_optional_and_validated(monkeypatch):
    monkeypatch.setenv("APP_ORIGIN", "http://testserver")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("EMAIL_FROM", "Bergscope <hello@bergscope.com>")
    monkeypatch.setattr(ledger_api, "rate", lambda *args, **kwargs: None)
    sent = {}
    monkeypatch.setattr(ledger_api.httpx, "post", lambda url, **kwargs: sent.update(kwargs) or ResendResponse())
    with TestClient(ledger_api.app) as client:
        headers = {"Origin": "http://testserver"}
        assert client.post("/api/contact", headers=headers, json=payload(campaign_source="hn")).status_code == 202
        assert "Launch campaign source: hn" in sent["json"]["text"]
        assert client.post("/api/contact", headers=headers, json=payload(campaign_source="arbitrary URL")).status_code == 422


def test_product_feedback_rating_is_delivered_and_validated(monkeypatch):
    monkeypatch.setenv("APP_ORIGIN", "http://testserver")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("EMAIL_FROM", "Bergscope <hello@bergscope.com>")
    monkeypatch.setattr(ledger_api, "rate", lambda *args, **kwargs: None)
    sent = {}
    monkeypatch.setattr(ledger_api.httpx, "post", lambda url, **kwargs: sent.update(kwargs) or ResendResponse())
    with TestClient(ledger_api.app) as client:
        headers = {"Origin": "http://testserver"}
        assert client.post("/api/contact", headers=headers, json=payload(topic="Product feedback", rating=4)).status_code == 202
        assert "Product rating: 4/5" in sent["json"]["text"]
        assert client.post("/api/contact", headers=headers, json=payload(rating=4)).status_code == 422
        assert client.post("/api/contact", headers=headers, json=payload(topic="Product feedback", rating=6)).status_code == 422
