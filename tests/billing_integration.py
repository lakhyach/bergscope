"""Run with local Compose PostgreSQL and Redis. Uses synthetic provider deliveries."""
import hmac
import json
import os
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from fastapi.testclient import TestClient
from iceberg_ledger.api import app
from iceberg_ledger.db import transaction

os.environ.setdefault("DATABASE_URL", "postgresql://ledger:ledger-local@127.0.0.1:55432/ledger")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:56379/0")
os.environ["STRIPE_WEBHOOK_SECRET"] = "whsec_local_fixture"
os.environ["STRIPE_PRICE_PLATFORM"] = "price_fixture"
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


def main():
    with TestClient(app) as client:
        registered = client.post("/api/auth/signup", headers=ORIGIN, json={
            "email": "billing-" + uuid4().hex + "@example.test", "password": "strong-test-passphrase-only",
            "workspace": "Billing fixture", "legal_acceptance": True,
        })
        assert registered.status_code == 201, registered.text
        workspace = registered.json()["workspace"]
        base = "/api/workspaces/" + workspace
        stripe_event(client, "customer.subscription.updated", {
            "id": "sub_fixture", "object": "subscription", "status": "active",
            "customer": "cus_fixture", "metadata": {"workspace": workspace},
            "items": {"data": [{"price": {"id": "price_fixture"}}]},
        })
        assert client.get(base + "/billing").json()["runLimit"] == 30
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


if __name__ == "__main__":
    main()
