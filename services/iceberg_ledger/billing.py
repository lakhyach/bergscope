import base64
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import quote, urlencode, urlparse
from uuid import UUID, uuid4

import httpx
import stripe

from .db import transaction

ProviderName = Literal["stripe", "paddle", "lemon", "dodo"]
PLANS = ("design_partner", "platform", "enterprise")
ACTIVE = {"active", "trialing", "on_trial", "trial"}
MOR = {"paddle", "lemon", "dodo"}
PLAN_LIMITS = {
    "design_partner": (10, 25),
    "platform": (30, 100),
    "enterprise": (150, 500),
}
MONITOR_LIMITS = {
    "design_partner": 2,
    "platform": 10,
    "enterprise": 50,
}
FREE_LIMITS = (3, 1)

# Use UTC regardless of the database session timezone for both quota checks
# and the customer-visible reset date.
MONTH_START_SQL = "date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'"
MONTH_RESET_SQL = "(date_trunc('month', now() AT TIME ZONE 'UTC') + interval '1 month') AT TIME ZONE 'UTC'"


class PlanScopeExceeded(ValueError):
    """A requested storage prefix falls outside the Design Partner entitlement."""


@dataclass(frozen=True)
class BillingEvent:
    identity: str
    at: datetime
    workspace: UUID
    kind: str
    values: dict


def parse_time(value):
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, UTC)
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError("Provider time must include a timezone")
    return result


def secret(provider):
    value = os.environ.get(f"{provider.upper()}_WEBHOOK_SECRET")
    if not value:
        raise LookupError("Billing provider is disabled")
    return value


def signature_ok(key, message, actual, fmt="hex"):
    verified = hmac.new(key, message, hashlib.sha256)
    expected = verified.hexdigest() if fmt == "hex" else base64.b64encode(verified.digest()).decode()
    return hmac.compare_digest(expected, actual)


def time_window(stamp):
    if abs(datetime.now(UTC).timestamp() - int(stamp)) > 300:
        raise ValueError("Stale webhook")


def authenticated_body(provider: ProviderName, raw, headers):
    signed_secret = secret(provider)
    if provider == "stripe":
        return stripe.Webhook.construct_event(raw, headers.get("stripe-signature", ""), signed_secret).to_dict()
    if provider == "paddle":
        parts = dict(field.split("=", 1) for field in headers.get("paddle-signature", "").split(";") if "=" in field)
        stamp = parts["ts"]
        time_window(stamp)
        valid = signature_ok(signed_secret.encode(), stamp.encode() + b":" + raw, parts["h1"])
    elif provider == "lemon":
        valid = signature_ok(signed_secret.encode(), raw, headers.get("x-signature", ""))
    else:
        stamp = headers.get("webhook-timestamp", "")
        webhook_id = headers.get("webhook-id", "")
        time_window(stamp)
        if not webhook_id:
            raise ValueError("Missing webhook ID")
        key = base64.b64decode(signed_secret.removeprefix("whsec_"), validate=True)
        valid = any(signature_ok(key, f"{webhook_id}.{stamp}.".encode() + raw, value[3:], "base64")
                    for value in headers.get("webhook-signature", "").split() if value.startswith("v1,"))
    if not valid:
        raise ValueError("Invalid webhook signature")
    return json.loads(raw)


def configured_plan(provider, price):
    for plan in PLANS:
        if price and os.environ.get(f"{provider.upper()}_PRICE_{plan.upper()}") == str(price):
            return plan
    return None


def provider_checkout_ready(provider, plan=None):
    """Require both checkout and signed entitlement delivery before taking payment."""
    names = {
        "stripe": ("STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"),
        "paddle": ("PADDLE_API_KEY", "PADDLE_WEBHOOK_SECRET"),
        "dodo": ("DODO_API_KEY", "DODO_WEBHOOK_SECRET"),
    }
    required = names.get(provider)
    if not required or not all(os.environ.get(name) for name in required):
        return False
    if plan is not None and (plan not in PLANS or not os.environ.get(f"{provider.upper()}_PRICE_{plan.upper()}")):
        return False
    if os.environ.get("APP_ENV") == "production":
        if provider == "stripe" and not os.environ["STRIPE_SECRET_KEY"].startswith("sk_live_"):
            return False
        if provider == "paddle" and os.environ.get("PADDLE_SANDBOX", "true").lower() != "false":
            return False
        if provider == "dodo" and os.environ.get("DODO_SANDBOX", "true").lower() != "false":
            return False
    return True


def normal_event(provider: ProviderName, body, raw, headers):
    data = body["data"]
    if provider == "stripe":
        data = data["object"]
        event_type, identity, at = body["type"], body["id"], parse_time(body["created"])
        relationship = data.get("parent") or {}
        parent_subscription = relationship.get("subscription_details") or {}
        metadata = data.get("metadata") or parent_subscription.get("metadata") or {}
        workspace = metadata.get("workspace")
        if event_type.startswith("customer.subscription."):
            items = data.get("items", {}).get("data", [])
            plan = configured_plan(provider, items[0]["price"]["id"]) if items else None
            values = {"subscription": data["id"], "customer": data.get("customer"),
                      "status": data["status"], "plan": plan}
            kind = "subscription"
        elif event_type == "invoice.paid":
            tax_ids = data.get("customer_tax_ids") or []
            values = {"invoice": data["id"], "amount": int(data["amount_paid"]), "currency": data["currency"],
                      "name": data.get("customer_name") or "Customer",
                      "tax_id": tax_ids[0].get("value") if tax_ids else None}
            kind = "invoice"
        else:
            return None
    elif provider == "paddle":
        event_type, identity, at = body["event_type"], body["event_id"], parse_time(body["occurred_at"])
        workspace = (data.get("custom_data") or {}).get("workspace")
        if event_type.startswith("subscription."):
            items = data.get("items") or []
            values = {"subscription": data["id"], "customer": data.get("customer_id"), "status": data["status"],
                      "plan": configured_plan(provider, items[0]["price"]["id"]) if items else None}
            kind = "subscription"
        elif event_type == "transaction.completed":
            totals = data["details"]["totals"]
            billing = data.get("billing_details") or {}
            values = {"invoice": data["id"], "amount": int(totals["total"]), "currency": data["currency_code"],
                      "name": billing.get("business_name") or "Customer", "tax_id": billing.get("tax_identifier")}
            kind = "invoice"
        else:
            return None
    elif provider == "lemon":
        meta = body["meta"]
        event_type = meta["event_name"]
        identity = hashlib.sha256(raw).hexdigest()
        attributes = data["attributes"]
        at = parse_time(attributes.get("updated_at") or attributes["created_at"])
        workspace = (meta.get("custom_data") or {}).get("workspace")
        if data.get("type") == "subscriptions" and event_type.startswith("subscription_"):
            values = {"subscription": data["id"], "customer": str(attributes["customer_id"]),
                      "status": attributes["status"], "plan": configured_plan(provider, attributes.get("variant_id"))}
            kind = "subscription"
        elif event_type in {"subscription_payment_success", "order_created"} and attributes.get("status") == "paid":
            values = {"invoice": data["id"], "amount": int(attributes["total"]), "currency": attributes["currency"],
                      "name": attributes.get("user_name") or "Customer", "tax_id": attributes.get("tax_identifier")}
            kind = "invoice"
        else:
            return None
    else:
        event_type, identity, at = body["type"], headers["webhook-id"], parse_time(body["timestamp"])
        workspace = (data.get("metadata") or {}).get("workspace")
        if event_type.startswith("subscription."):
            customer = data.get("customer") or {}
            values = {"subscription": data["subscription_id"], "customer": customer.get("customer_id"),
                      "status": data["status"], "plan": configured_plan(provider, data.get("product_id")),
                      "past_due_ends_at": parse_time(data["past_due_ends_at"])
                      if data.get("past_due_ends_at") else None}
            kind = "subscription"
        elif event_type == "payment.succeeded":
            customer = data.get("customer") or {}
            values = {"invoice": data["payment_id"], "amount": int(data["total_amount"]),
                      "currency": data["currency"], "name": customer.get("name") or "Customer",
                      "tax_id": data.get("tax_id")}
            kind = "invoice"
        else:
            return None
    if not workspace:
        return None
    if kind == "subscription" and not values["plan"]:
        values["plan"] = "unmapped"
    if kind == "invoice" and (values["amount"] < 0 or len(values["currency"]) != 3):
        raise ValueError("Invalid invoice amount")
    return BillingEvent(identity, at, UUID(workspace), kind, values)


def persist_event(provider, event: BillingEvent):
    values = event.values
    with transaction(event.workspace) as tx:
        if not tx.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (event.workspace,)).fetchone():
            return False
        created = tx.execute("""INSERT INTO billing_events(provider,provider_event) VALUES(%s,%s)
                                 ON CONFLICT DO NOTHING""", (provider, event.identity))
        if not created.rowcount:
            return False
        if event.kind == "subscription":
            old = tx.execute("SELECT status FROM billing_accounts WHERE workspace_id=%s", (event.workspace,)).fetchone()
            changed = tx.execute(
                """INSERT INTO billing_accounts(workspace_id,provider,subscription,customer,status,plan,event_time,
                   past_due_ends_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT(workspace_id) DO UPDATE SET provider=excluded.provider,
                   subscription=excluded.subscription,customer=excluded.customer,status=excluded.status,
                   plan=excluded.plan,event_time=excluded.event_time,past_due_ends_at=excluded.past_due_ends_at
                   WHERE (billing_accounts.event_time < excluded.event_time
                     OR (billing_accounts.event_time = excluded.event_time
                         AND billing_accounts.subscription = excluded.subscription
                         AND billing_accounts.status IN ('active','trialing','on_trial','trial')
                         AND excluded.status IN ('cancelled','canceled','expired','failed','past_due','unpaid')))
                   AND (billing_accounts.provider=excluded.provider OR billing_accounts.status NOT IN
                        ('active','trialing','on_trial','trial','past_due'))
                   AND (billing_accounts.subscription=excluded.subscription
                        OR (billing_accounts.status NOT IN ('active','trialing','on_trial','trial','past_due')
                            AND excluded.status IN ('active','trialing','on_trial','trial')))""",
                (event.workspace, provider, values["subscription"], values["customer"], values["status"],
                 values["plan"], event.at, values.get("past_due_ends_at")),
            )
            if changed.rowcount and not (account_has_paid_access({
                "status": values["status"], "past_due_ends_at": values.get("past_due_ends_at")
            }) and values["plan"] == "design_partner"):
                tx.execute("DELETE FROM workspace_plan_scopes WHERE workspace_id=%s", (event.workspace,))
            if changed.rowcount and values["status"] in ACTIVE:
                tx.execute("DELETE FROM checkout_reservations WHERE workspace_id=%s", (event.workspace,))
            if changed.rowcount and values["status"] in {"cancelled", "canceled"} and (
                old and old["status"] in ACTIVE | {"past_due"}
            ):
                tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'subscription_cancelled')", (event.workspace,))
            if changed.rowcount and values["status"] == "active" and values["plan"] in PLANS and (
                not old or old["status"] != "active"
            ):
                tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'upgrade_completed')", (event.workspace,))
        else:
            profile = tx.execute("SELECT buyer_name,tax_id FROM billing_profiles WHERE workspace_id=%s",
                                 (event.workspace,)).fetchone()
            buyer_name = profile["buyer_name"] if profile and values["name"] == "Customer" else values["name"]
            tax_id = values["tax_id"] or (profile["tax_id"] if profile else None)
            tx.execute(
                """INSERT INTO invoices(workspace_id,provider,provider_invoice,currency,minor_amount,buyer_name,
                   tax_id,paid_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                (event.workspace, provider, values["invoice"], values["currency"].upper(), values["amount"],
                 buyer_name, tax_id, event.at),
            )
    return True


def checkout(provider, plan, workspace, email, *, idempotency_key=None):
    if not provider_checkout_ready(provider, plan):
        raise LookupError("Billing checkout and signed entitlement delivery are not fully configured")
    price = os.environ.get(f"{provider.upper()}_PRICE_{plan.upper()}")
    origin = os.environ.get("APP_ORIGIN", "http://localhost:3000")
    if not price:
        raise LookupError("Plan is unavailable on that provider")
    if provider == "stripe":
        client = stripe.StripeClient(os.environ["STRIPE_SECRET_KEY"])
        result = client.v1.checkout.sessions.create({
            "mode": "subscription", "customer_email": email, "tax_id_collection": {"enabled": True},
            "line_items": [{"price": price, "quantity": 1}], "success_url": f"{origin}/workspace?billing=return",
            "cancel_url": f"{origin}/workspace?billing=cancel",
            "subscription_data": {"metadata": {"workspace": str(workspace)}, "trial_period_days": 14},
        }, options={"idempotency_key": str(idempotency_key)} if idempotency_key else None)
        return result.url
    if provider == "paddle":
        base = "https://sandbox-api.paddle.com" if os.environ.get("PADDLE_SANDBOX", "true") == "true" else "https://api.paddle.com"
        response = httpx.post(base + "/transactions", headers={"Authorization": "Bearer " + os.environ["PADDLE_API_KEY"]},
                              json={"items": [{"price_id": price, "quantity": 1}],
                                    "custom_data": {"workspace": str(workspace)}}, timeout=15)
        response.raise_for_status()
        return response.json()["data"]["checkout"]["url"]
    if provider == "dodo":
        base = "https://test.dodopayments.com" if os.environ.get("DODO_SANDBOX", "true") == "true" else "https://live.dodopayments.com"
        headers = {"Authorization": "Bearer " + os.environ["DODO_API_KEY"]}
        if idempotency_key:
            headers["Idempotency-Key"] = str(idempotency_key)
        response = httpx.post(base + "/checkouts", headers=headers,
                              json={"product_cart": [{"product_id": price, "quantity": 1}],
                                    "metadata": {"workspace": str(workspace)}, "return_url": origin + "/workspace?billing=return",
                                    "customer": {"email": email}}, timeout=15)
        response.raise_for_status()
        link = response.json().get("checkout_url")
        parsed = urlparse(link if isinstance(link, str) else "")
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                or not (parsed.hostname == "dodopayments.com" or parsed.hostname.endswith(".dodopayments.com"))):
            raise LookupError("Dodo returned an invalid checkout URL")
        return link
    raise LookupError("Legacy Lemon Squeezy storefronts use their own checkout")


def dodo_customer_portal(customer_id):
    """Create a short-lived Dodo portal session for a server-verified customer."""
    api_key = os.environ.get("DODO_API_KEY")
    if not api_key or not customer_id:
        raise LookupError("Dodo customer portal is not configured")
    base = "https://test.dodopayments.com" if os.environ.get("DODO_SANDBOX", "true") == "true" else "https://live.dodopayments.com"
    origin = os.environ.get("APP_ORIGIN", "http://localhost:3000").rstrip("/")
    query = urlencode({"return_url": origin + "/workspace"})
    response = httpx.post(
        f"{base}/customers/{quote(customer_id, safe='')}/customer-portal/session?{query}",
        headers={"Authorization": "Bearer " + api_key}, timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    link = payload.get("link") if isinstance(payload, dict) else None
    parsed = urlparse(link or "")
    if (parsed.scheme != "https" or not parsed.hostname
            or not (parsed.hostname == "dodopayments.com" or parsed.hostname.endswith(".dodopayments.com"))):
        raise LookupError("Dodo returned an invalid customer portal URL")
    return link


def limits(tx, workspace):
    account = tx.execute("SELECT plan,status,past_due_ends_at FROM billing_accounts WHERE workspace_id=%s",
                         (workspace,)).fetchone()
    if account and account["plan"] in PLANS and account_has_paid_access(account):
        return PLAN_LIMITS[account["plan"]]
    return FREE_LIMITS


def monitor_limit(tx, workspace):
    account = tx.execute("SELECT plan,status,past_due_ends_at FROM billing_accounts WHERE workspace_id=%s",
                         (workspace,)).fetchone()
    if account and account["plan"] in MONITOR_LIMITS and account_has_paid_access(account):
        return MONITOR_LIMITS[account["plan"]]
    return 1


def account_has_paid_access(account, *, now=None):
    """Honor Dodo's billing grace window, but only through its explicit deadline."""
    status = account["status"]
    if status in ACTIVE:
        return True
    if status != "past_due":
        return False
    grace_deadline = account.get("past_due_ends_at")
    return bool(grace_deadline and grace_deadline > (now or datetime.now(UTC)))


def enforce_design_partner_scope(tx, workspace, scope, *, bind_if_unset=True):
    """Bind a Design Partner workspace to one bucket/prefix pair.

    The scope is bound on the first accepted scan or monitor. The workspace row
    lock serializes concurrent first requests so two prefixes cannot be bound.
    Other plans retain their existing multi-prefix behavior.
    """
    account = tx.execute("SELECT plan,status,past_due_ends_at FROM billing_accounts WHERE workspace_id=%s",
                         (workspace,)).fetchone()
    if not account or account["plan"] != "design_partner" or not account_has_paid_access(account):
        return

    tx.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (workspace,))
    existing = tx.execute(
        "SELECT bucket,prefix FROM workspace_plan_scopes WHERE workspace_id=%s FOR UPDATE", (workspace,)
    ).fetchone()
    bucket = scope["bucket"] if isinstance(scope, dict) else scope.bucket
    prefix = scope["prefix"] if isinstance(scope, dict) else scope.prefix
    if existing:
        if existing["bucket"] != bucket or existing["prefix"] != prefix:
            raise PlanScopeExceeded(
                "Design Partner includes one Iceberg S3 bucket prefix. Contact support to review a scope change."
            )
        return
    if not bind_if_unset:
        raise PlanScopeExceeded("Confirm the Design Partner prefix with a manual scan before monitors can run.")
    tx.execute(
        "INSERT INTO workspace_plan_scopes(workspace_id,bucket,prefix) VALUES (%s,%s,%s)",
        (workspace, bucket, prefix),
    )


def table_count(bundle):
    """Count distinct non-baseline Iceberg tables in a normalized evidence bundle."""
    return len({(root.catalog, root.namespace, root.table)
                for root in bundle.index.roots if not root.baseline})


def check_table_limit(bundle, maximum):
    count = table_count(bundle)
    if count > maximum:
        raise ValueError(f"Capture contains {count} Iceberg tables; the plan allows {maximum} per capture")
    return count


def charge_run(tx, workspace):
    maximum, _ = limits(tx, workspace)
    tx.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (workspace,))
    used = tx.execute(f"""SELECT count(*) AS n FROM run_usage WHERE workspace_id=%s
                         AND created_at >= {MONTH_START_SQL}""", (workspace,)).fetchone()["n"]
    if used >= maximum:
        return False
    tx.execute("INSERT INTO run_usage(id,workspace_id) VALUES (%s,%s)", (uuid4(), workspace))
    tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'run_requested')", (workspace,))
    return True


def store_meter_event(tx, workspace, run_id):
    """Optional Stripe usage meter, sent only by the explicitly enabled worker."""
    row = tx.execute("SELECT customer FROM billing_accounts WHERE workspace_id=%s AND provider='stripe'",
                     (workspace,)).fetchone()
    if row and row["customer"] and os.environ.get("STRIPE_USAGE_EVENT"):
        stripe.StripeClient(os.environ["STRIPE_SECRET_KEY"]).v1.billing.meter_events.create({
            "event_name": os.environ["STRIPE_USAGE_EVENT"], "identifier": str(run_id),
            "payload": {"stripe_customer_id": row["customer"], "value": "1"},
        }, options={"idempotency_key": str(run_id)})
