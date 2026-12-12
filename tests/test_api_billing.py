import base64
import hmac
import json
from datetime import UTC, datetime
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger import billing
from iceberg_ledger.api import app
from iceberg_ledger.billing import authenticated_body, check_table_limit, normal_event, table_count
from iceberg_ledger.bundle import Root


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


def test_dodo_checkout_uses_live_product_and_workspace_metadata(monkeypatch):
    workspace = uuid4()
    request = {}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"checkout_url": "https://checkout.dodopayments.com/session"}

    def post(url, **kwargs):
        request.update(url=url, **kwargs)
        return Response()

    monkeypatch.setattr(billing.httpx, "post", post)
    monkeypatch.setenv("DODO_SANDBOX", "false")
    monkeypatch.setenv("DODO_API_KEY", "live_test_key")
    monkeypatch.setenv("DODO_PRICE_PLATFORM", "pdt_platform")
    monkeypatch.setenv("APP_ORIGIN", "https://bergscope.com")

    result = billing.checkout("dodo", "platform", workspace, "buyer@example.test")

    assert result == "https://checkout.dodopayments.com/session"
    assert request["url"] == "https://live.dodopayments.com/checkouts"
    assert request["headers"] == {"Authorization": "Bearer live_test_key"}
    assert request["json"] == {
        "product_cart": [{"product_id": "pdt_platform", "quantity": 1}],
        "metadata": {"workspace": str(workspace)},
        "return_url": "https://bergscope.com/workspace",
        "customer": {"email": "buyer@example.test"},
    }
    assert request["timeout"] == 15


def test_dodo_subscription_webhook_maps_product_to_plan(monkeypatch):
    workspace = str(uuid4())
    product_id = "pdt_enterprise"
    monkeypatch.setenv("DODO_PRICE_ENTERPRISE", product_id)
    raw = json.dumps({"type": "subscription.active", "timestamp": datetime.now(UTC).isoformat(),
                      "data": {"subscription_id": "sub_test", "product_id": product_id,
                               "status": "active", "metadata": {"workspace": workspace},
                               "customer": {"customer_id": "cus_test"}}}).encode()

    event = normal_event("dodo", json.loads(raw), raw, {"webhook-id": "evt_test"})

    assert str(event.workspace) == workspace
    assert event.kind == "subscription"
    assert event.values == {"subscription": "sub_test", "customer": "cus_test",
                            "status": "active", "plan": "enterprise"}


def test_plan_limits_match_published_tiers():
    assert billing.PLAN_LIMITS == {
        "design_partner": (10, 25),
        "platform": (30, 100),
        "enterprise": (150, 500),
    }
    assert billing.FREE_LIMITS == (3, 1)


def test_table_allowance_counts_distinct_active_tables_and_rejects_overage():
    bundle = SimpleNamespace(index=SimpleNamespace(roots=[
        Root(catalog="glue", namespace="analytics", table="events", metadata="s3://lake/p/metadata/v1.json"),
        Root(catalog="glue", namespace="analytics", table="events", metadata="s3://lake/p/metadata/v2.json"),
        Root(catalog="glue", namespace="analytics", table="events", metadata="s3://lake/p/metadata/base.json", baseline=True),
        Root(catalog="glue", namespace="analytics", table="users", metadata="s3://lake/p/metadata/users.json"),
    ]))

    assert table_count(bundle) == 2
    assert check_table_limit(bundle, 2) == 2
    try:
        check_table_limit(bundle, 1)
    except ValueError as error:
        assert "allows 1 per capture" in str(error)
    else:
        raise AssertionError("over-limit table capture was accepted")
