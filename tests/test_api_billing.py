import base64
import hmac
import json
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger.api import app
from iceberg_ledger.billing import authenticated_body, normal_event


def test_ungated_sandbox_verifier_and_exports():
    with TestClient(app) as client:
        report = client.get("/api/demo/polaris").json()
        assert report["payload"]["verdict"] == "Retained / Leaked"
        verified = client.post("/api/verify", json=report).json()
        assert verified["valid"] and verified["trustedIssuer"]
        assert client.get("/api/verify/" + report["fingerprint"]).json()["registered"]
        assert client.get("/api/demo/polaris/export/pdf").content.startswith(b"%PDF")
        assert "workpaper" in client.get("/api/demo/polaris/export/html").text
        assert client.get("/api/demo/polaris/bundle").content.startswith(b"PK")
        assert client.get("/api/workspaces/" + str(uuid4()) + "/scans").status_code == 401
        assert client.post("/api/auth/logout", headers={"Origin": "https://invalid.example"}).status_code == 403


def test_invalid_billing_is_rejected(monkeypatch):
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test_demo")
    monkeypatch.setenv("PADDLE_WEBHOOK_SECRET", "test_demo")
    with TestClient(app) as client:
        assert client.post("/api/billing/stripe/webhook", content=b"{}").status_code == 400
        assert client.post("/api/billing/paddle/webhook", content=b"{}").status_code == 400


def test_paddle_authenticated_subscription(monkeypatch):
    monkeypatch.setenv("PADDLE_WEBHOOK_SECRET", "test_demo")
    monkeypatch.setenv("PADDLE_PRICE_PLATFORM", "pri_platform")
    stamp = str(int(datetime.now(UTC).timestamp()))
    workspace = str(uuid4())
    raw = json.dumps({"event_type": "subscription.updated", "event_id": "evt_test", "occurred_at":
                      datetime.now(UTC).isoformat(), "data": {"id": "sub_test", "customer_id": "ctm_test",
                      "custom_data": {"workspace": workspace}, "status": "active",
                      "items": [{"price": {"id": "pri_platform"}}]}}).encode()
    sig = hmac.new(b"test_demo", stamp.encode() + b":" + raw, sha256).hexdigest()
    body = authenticated_body("paddle", raw, {"paddle-signature": f"ts={stamp};h1={sig}"})
    event = normal_event("paddle", body, raw, {})
    assert str(event.workspace) == workspace and event.values["plan"] == "platform"


def test_dodo_and_lemon_signature_encodings(monkeypatch):
    stamp = str(int(datetime.now(UTC).timestamp()))
    monkeypatch.setenv("DODO_WEBHOOK_SECRET", "whsec_" + base64.b64encode(b"test").decode())
    monkeypatch.setenv("LEMON_WEBHOOK_SECRET", "test")
    raw = b'{"hello": "world"}'
    dodo_message = f"evt.{stamp}.".encode() + raw
    dodo_sig = base64.b64encode(hmac.new(b"test", dodo_message, sha256).digest()).decode()
    assert authenticated_body("dodo", raw, {"webhook-id": "evt", "webhook-timestamp": stamp,
                                             "webhook-signature": "v1," + dodo_sig}) == {"hello": "world"}
    lemon_sig = hmac.new(b"test", raw, sha256).hexdigest()
    assert authenticated_body("lemon", raw, {"x-signature": lemon_sig}) == {"hello": "world"}
