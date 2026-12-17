"""Run with local Compose PostgreSQL and Redis. Uses synthetic provider deliveries."""
import base64
import hmac
import json
import os
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger.api import app
from iceberg_ledger.db import transaction

os.environ.setdefault("DATABASE_URL", "postgresql://ledger:ledger-local@127.0.0.1:55432/ledger")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:56379/0")
os.environ["STRIPE_WEBHOOK_SECRET"] = "whsec_local_fixture"
os.environ["STRIPE_PRICE_PLATFORM"] = "price_fixture"
DODO_SIGNING_KEY = b"local_dodo_signing_key"
os.environ["DODO_WEBHOOK_SECRET"] = "whsec_" + base64.b64encode(DODO_SIGNING_KEY).decode()
os.environ["DODO_PRICE_PLATFORM"] = "pdt_platform_fixture"
ORIGIN = {"Origin": "http://localhost:3000"}


def stripe_event(client, event, obj):
    stamp = int(datetime.now(UTC).timestamp())
    raw = json.dumps({"id": "evt_" + uuid4().hex, "object": "event", "livemode": False,
                      "type": event, "created": stamp, "data": {"object": obj}})
    signature = hmac.new(b"whsec_local_fixture", f"{stamp}.{raw}".encode(), sha256).hexdigest()
    headers = {"Stripe-Signature": f"t={stamp},v1={signature}"}
    for _ in range(2):
        response = client.post("/api/billing/stripe/webhook", content=raw, headers=headers)
        assert response.status_code == 200, response.text


def dodo_event(client, event_id, event_type, workspace, status, at):
    stamp = int(datetime.now(UTC).timestamp())
    raw = json.dumps({"type": event_type, "timestamp": at.isoformat(), "data": {
        "subscription_id": "sub_dodo_fixture", "product_id": "pdt_platform_fixture", "status": status,
        "metadata": {"workspace": workspace}, "customer": {"customer_id": "cus_dodo_fixture"},
    }}).encode()
    signed_content = f"{event_id}.{stamp}.".encode() + raw
    signature = base64.b64encode(hmac.new(DODO_SIGNING_KEY, signed_content, sha256).digest()).decode()
    return client.post("/api/billing/dodo/webhook", content=raw, headers={
        "webhook-id": event_id, "webhook-timestamp": str(stamp), "webhook-signature": "v1," + signature,
        "content-type": "application/json",
    })


def main():
    with TestClient(app) as client:
        registered = client.post("/api/auth/signup", headers=ORIGIN, json={
            "email": "billing-" + uuid4().hex + "@example.test", "password": "strong-test-passphrase-only",
            "workspace": "Billing fixture", "legal_acceptance": True,
        })
        assert registered.status_code == 201, registered.text
        workspace = registered.json()["workspace"]
        base = "/api/workspaces/" + workspace
        # Exercise reservation persistence and RLS without contacting a payment provider.
        with patch("iceberg_ledger.api.checkout", return_value="https://checkout.example.test/session") as checkout:
            selection = {"provider": "dodo", "plan": "platform"}
            first = client.post(base + "/billing/checkout", headers=ORIGIN, json=selection)
            second = client.post(base + "/billing/checkout", headers=ORIGIN, json=selection)
            conflict = client.post(base + "/billing/checkout", headers=ORIGIN,
                                   json={"provider": "dodo", "plan": "enterprise"})
            assert first.status_code == second.status_code == 200, (first.text, second.text)
            assert first.json() == second.json() and checkout.call_count == 1
            assert conflict.status_code == 409, conflict.text
        with transaction(uuid4()) as tx:
            assert tx.execute("SELECT count(*) AS n FROM checkout_reservations").fetchone()["n"] == 0
        stripe_event(client, "customer.subscription.updated", {
            "id": "sub_fixture", "object": "subscription", "status": "active",
            "customer": "cus_fixture", "metadata": {"workspace": workspace},
            "items": {"data": [{"price": {"id": "price_fixture"}}]},
        })
        assert client.get(base + "/billing").json()["runLimit"] == 30
        with transaction(workspace) as tx:
            assert tx.execute("SELECT count(*) AS n FROM checkout_reservations").fetchone()["n"] == 0
        stripe_event(client, "invoice.paid", {
            "id": "in_fixture", "object": "invoice", "currency": "usd", "amount_paid": 99900,
            "customer_name": "Synthetic Company", "customer_tax_ids": [{"type": "in_gst", "value": "DEMO-GSTIN"}],
            "parent": {"subscription_details": {"metadata": {"workspace": workspace}}},
        })
        invoice = client.get(base + "/billing/invoices/stripe/in_fixture")
        assert invoice.status_code == 200 and invoice.content.startswith(b"%PDF")
        assert len(client.get(base + "/billing").json()["invoices"]) == 1
        with transaction(workspace) as tx:
            assert tx.execute("SELECT count(*) AS n FROM invoices").fetchone()["n"] == 1
        with transaction(uuid4()) as tx:
            assert tx.execute("SELECT count(*) AS n FROM invoices").fetchone()["n"] == 0
        print("Signed Stripe subscription and invoice applied once; PDF and RLS checks passed.")

        dodo_registered = client.post("/api/auth/signup", headers=ORIGIN, json={
            "email": "dodo-billing-" + uuid4().hex + "@example.test", "password": "strong-test-passphrase-only",
            "workspace": "Dodo billing fixture", "legal_acceptance": True,
        })
        assert dodo_registered.status_code == 201, dodo_registered.text
        dodo_workspace = dodo_registered.json()["workspace"]
        now = datetime.now(UTC).replace(microsecond=0)
        activation = dodo_event(client, "evt_dodo_active", "subscription.active", dodo_workspace, "active", now)
        duplicate = dodo_event(client, "evt_dodo_active", "subscription.active", dodo_workspace, "active", now)
        assert activation.status_code == duplicate.status_code == 200
        with transaction(dodo_workspace) as tx:
            assert tx.execute("SELECT count(*) AS n FROM billing_events WHERE provider='dodo'").fetchone()["n"] == 1
        assert client.get("/api/workspaces/" + dodo_workspace + "/billing").json()["runLimit"] == 30

        cancelled_at = now + timedelta(seconds=1)
        cancelled = dodo_event(client, "evt_dodo_cancelled", "subscription.cancelled",
                               dodo_workspace, "cancelled", cancelled_at)
        stale = dodo_event(client, "evt_dodo_delayed_active", "subscription.active",
                           dodo_workspace, "active", now)
        assert cancelled.status_code == stale.status_code == 200
        billing_state = client.get("/api/workspaces/" + dodo_workspace + "/billing").json()
        assert billing_state["account"]["status"] == "cancelled"
        assert billing_state["runLimit"] == 3
        print("Signed Dodo activation/cancellation, duplicate delivery, stale-event ordering, and plan limits passed.")

        tied = client.post("/api/auth/signup", headers=ORIGIN, json={
            "email": "tied-" + uuid4().hex + "@example.test", "password": "strong-test-passphrase-only",
            "workspace": "Tied events fixture", "legal_acceptance": True,
        })
        assert tied.status_code == 201
        tied_workspace = tied.json()["workspace"]
        assert dodo_event(client, "evt_tied_active", "subscription.active", tied_workspace, "active", now).status_code == 200
        assert dodo_event(client, "evt_tied_cancel", "subscription.cancelled", tied_workspace, "cancelled", now).status_code == 200
        tied_state = client.get("/api/workspaces/" + tied_workspace + "/billing").json()
        assert tied_state["account"]["status"] == "cancelled"
        assert tied_state["runLimit"] == 3
        print("Same-second cancellation removes paid access.")


if __name__ == "__main__":
    main()
