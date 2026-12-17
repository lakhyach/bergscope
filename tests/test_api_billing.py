import base64
import hmac
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest
import redis
from fastapi import HTTPException
from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module
from iceberg_ledger import billing
from iceberg_ledger.api import app
from iceberg_ledger.billing import (
    PlanScopeExceeded,
    authenticated_body,
    charge_run,
    check_table_limit,
    enforce_design_partner_scope,
    normal_event,
    table_count,
)
from iceberg_ledger.bundle import Root
from iceberg_ledger.model import Scope
from iceberg_ledger.worker import queue


def test_pending_checkout_is_reused_and_conflicting_plan_is_rejected(monkeypatch):
    from contextlib import contextmanager

    workspace = uuid4()
    reservations = {}
    calls = []

    class Transaction:
        def execute(self, query, params):
            if "SELECT status FROM billing_accounts" in query:
                return SimpleNamespace(fetchone=lambda: None)
            if "SELECT id,provider,plan,checkout_url" in query:
                return SimpleNamespace(fetchone=lambda: reservations or None)
            if "INSERT INTO checkout_reservations" in query:
                reservations.update(id=params[1], provider=params[2], plan=params[3], checkout_url=None)
            if "UPDATE checkout_reservations" in query:
                assert params[1:] == (workspace, reservations["id"])
                reservations["checkout_url"] = params[0]
                return SimpleNamespace(fetchone=lambda: {"id": reservations["id"]})
            return SimpleNamespace()

    @contextmanager
    def transaction(scope):
        assert scope == workspace
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "check_origin", lambda _: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *a, **kw: None)
    monkeypatch.setattr(api_module, "rate", lambda *a: None)
    monkeypatch.setattr(api_module, "user_for", lambda _: {"email": "buyer@example.test"})
    monkeypatch.setattr(api_module, "checkout", lambda *args, **kwargs: calls.append((args, kwargs)) or "https://checkout.example")
    selection = SimpleNamespace(provider="dodo", plan="platform")
    first = api_module.start_checkout(workspace, selection, None)
    assert api_module.start_checkout(workspace, selection, None) == first
    with pytest.raises(HTTPException) as error:
        api_module.start_checkout(workspace, SimpleNamespace(provider="dodo", plan="enterprise"), None)
    assert error.value.status_code == 409
    assert len(calls) == 1
    assert calls[0][1]["idempotency_key"] == reservations["id"]


def test_monthly_run_quota_uses_separate_meter_that_survives_evidence_deletion(monkeypatch):
    workspace = uuid4()
    usage = []
    queries = []
    monkeypatch.setattr(billing, "limits", lambda _tx, _workspace: (1, 25))

    class Result:
        def fetchone(self):
            return {"n": len(usage)}

    class Transaction:
        def execute(self, query, params):
            queries.append(query)
            if "FROM run_usage" in query:
                return Result()
            if query.startswith("INSERT INTO run_usage"):
                usage.append(params)
            return Result()

    tx = Transaction()
    assert charge_run(tx, workspace)
    # Evidence deletion only removes the `runs` row; the independent usage ledger remains.
    assert not charge_run(tx, workspace)
    assert len(usage) == 1
    assert any("FROM run_usage" in query for query in queries)
    assert all("FROM runs" not in query for query in queries)


def test_celery_redis_queue_uses_long_blocking_pop_to_limit_idle_reads():
    options = queue.conf.broker_transport_options
    assert options["visibility_timeout"] == 900
    assert options["polling_interval"] == 10


def test_only_public_sandbox_rate_limit_falls_back_when_redis_is_unavailable(monkeypatch):
    class Pipeline:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def incr(self, _key):
            return self

        def expire(self, _key, _seconds):
            return self

        def execute(self):
            raise redis.RedisError("monthly command quota exhausted")

    class Client:
        def pipeline(self):
            return Pipeline()

    monkeypatch.setattr(api_module, "redis_client", Client)
    monkeypatch.setattr(api_module, "PROD", True)
    api_module._local_rate_windows.clear()

    bucket = "sandbox-test-" + str(uuid4())
    api_module.rate(bucket, 1, local_fallback=True)
    with pytest.raises(HTTPException) as limited:
        api_module.rate(bucket, 1, local_fallback=True)
    assert limited.value.status_code == 429

    with pytest.raises(HTTPException) as protected:
        api_module.rate("account:signup-test-" + str(uuid4()), 1)
    assert protected.value.status_code == 503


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


@pytest.mark.parametrize("status", ["active", "trialing", "on_trial", "trial", "past_due"])
def test_existing_subscription_cannot_start_another_checkout(monkeypatch, status):
    from contextlib import contextmanager

    class Transaction:
        def execute(self, _query, _params):
            return SimpleNamespace(fetchone=lambda: {"status": status})

    @contextmanager
    def transaction(_workspace):
        yield Transaction()

    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "check_origin", lambda _request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *args, **kwargs: None)
    monkeypatch.setattr(api_module, "rate", lambda *args: None)
    monkeypatch.setattr(api_module, "checkout", lambda *args: pytest.fail("checkout must not be created"))
    with pytest.raises(HTTPException) as error:
        api_module.start_checkout(uuid4(), SimpleNamespace(provider="dodo", plan="platform"), None)
    assert error.value.status_code == 409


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
    monkeypatch.setenv("DODO_WEBHOOK_SECRET", "whsec_fixture_secret")
    monkeypatch.setenv("DODO_PRICE_PLATFORM", "pdt_platform")
    monkeypatch.setenv("APP_ORIGIN", "https://bergscope.com")

    operation = uuid4()
    result = billing.checkout("dodo", "platform", workspace, "buyer@example.test", idempotency_key=operation)

    assert result == "https://checkout.dodopayments.com/session"
    assert request["url"] == "https://live.dodopayments.com/checkouts"
    assert request["headers"] == {"Authorization": "Bearer live_test_key", "Idempotency-Key": str(operation)}
    assert request["json"] == {
        "product_cart": [{"product_id": "pdt_platform", "quantity": 1}],
        "metadata": {"workspace": str(workspace)},
        "return_url": "https://bergscope.com/workspace?billing=return",
        "customer": {"email": "buyer@example.test"},
    }
    assert request["timeout"] == 15


def test_dodo_customer_portal_uses_server_customer_and_validates_session_url(monkeypatch):
    request = {}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"link": "https://customer.dodopayments.com/portal/session"}

    def post(url, **kwargs):
        request.update(url=url, **kwargs)
        return Response()

    monkeypatch.setattr(billing.httpx, "post", post)
    monkeypatch.setenv("DODO_SANDBOX", "false")
    monkeypatch.setenv("DODO_API_KEY", "fixture_key")
    monkeypatch.setenv("APP_ORIGIN", "https://bergscope.com")

    link = billing.dodo_customer_portal("cus_server_record")

    assert link == "https://customer.dodopayments.com/portal/session"
    assert request["url"] == (
        "https://live.dodopayments.com/customers/cus_server_record/customer-portal/session"
        "?return_url=https%3A%2F%2Fbergscope.com%2Fworkspace"
    )
    assert request["headers"] == {"Authorization": "Bearer fixture_key"}
    assert request["timeout"] == 15


def test_dodo_customer_portal_rejects_untrusted_session_url(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"link": "https://attacker.example/collect"}

    monkeypatch.setattr(billing.httpx, "post", lambda *args, **kwargs: Response())
    monkeypatch.setenv("DODO_API_KEY", "fixture_key")
    with pytest.raises(LookupError, match="invalid customer portal URL"):
        billing.dodo_customer_portal("cus_server_record")


@pytest.mark.parametrize("url", ["http://checkout.dodopayments.com/session", "https://dodopayments.com.evil.test/", None])
def test_dodo_checkout_rejects_invalid_redirect(monkeypatch, url):
    monkeypatch.setattr(billing, "provider_checkout_ready", lambda *_: True)
    monkeypatch.setenv("DODO_PRICE_PLATFORM", "product")
    monkeypatch.setenv("DODO_API_KEY", "test")

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"checkout_url": url}

    monkeypatch.setattr(billing.httpx, "post", lambda *args, **kwargs: Response())
    with pytest.raises(LookupError, match="invalid checkout URL"):
        billing.checkout("dodo", "platform", uuid4(), "buyer@example.test")


def test_checkout_is_blocked_until_signed_entitlement_delivery_is_configured(monkeypatch):
    monkeypatch.delenv("DODO_WEBHOOK_SECRET", raising=False)
    monkeypatch.setenv("DODO_API_KEY", "live_test_key")
    monkeypatch.setenv("DODO_PRICE_PLATFORM", "pdt_platform")
    monkeypatch.setenv("DODO_SANDBOX", "false")

    def unexpected_request(*args, **kwargs):
        raise AssertionError("checkout must not be created without a webhook secret")

    monkeypatch.setattr(billing.httpx, "post", unexpected_request)
    with pytest.raises(LookupError, match="signed entitlement delivery"):
        billing.checkout("dodo", "platform", uuid4(), "buyer@example.test")


def test_provider_readiness_requires_live_credentials_and_plan(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DODO_API_KEY", "live_test_key")
    monkeypatch.setenv("DODO_WEBHOOK_SECRET", "whsec_fixture_secret")
    monkeypatch.setenv("DODO_PRICE_PLATFORM", "pdt_platform")
    monkeypatch.setenv("DODO_SANDBOX", "false")

    assert billing.provider_checkout_ready("dodo", "platform")
    assert not billing.provider_checkout_ready("dodo", "enterprise")
    monkeypatch.setenv("DODO_SANDBOX", "true")
    assert not billing.provider_checkout_ready("dodo", "platform")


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
                            "status": "active", "plan": "enterprise", "past_due_ends_at": None}


def test_dodo_past_due_webhook_preserves_access_only_until_grace_deadline(monkeypatch):
    now = datetime.now(UTC)
    deadline = now.replace(microsecond=0)
    workspace = str(uuid4())
    product_id = "pdt_platform"
    monkeypatch.setenv("DODO_PRICE_PLATFORM", product_id)
    raw = json.dumps({"type": "subscription.past_due", "timestamp": now.isoformat(), "data": {
        "subscription_id": "sub_test", "product_id": product_id, "status": "past_due",
        "past_due_ends_at": deadline.isoformat(), "metadata": {"workspace": workspace},
        "customer": {"customer_id": "cus_test"},
    }}).encode()

    event = normal_event("dodo", json.loads(raw), raw, {"webhook-id": "evt_test"})

    assert event.values["past_due_ends_at"] == deadline
    account = {"status": "past_due", "past_due_ends_at": deadline}
    assert billing.account_has_paid_access(account, now=now.replace(microsecond=0) - timedelta(seconds=1))
    assert not billing.account_has_paid_access(account, now=deadline)
    assert not billing.account_has_paid_access({"status": "past_due", "past_due_ends_at": None}, now=now)


def test_plan_limits_match_published_tiers():
    assert billing.PLAN_LIMITS == {
        "design_partner": (10, 25),
        "platform": (30, 100),
        "enterprise": (150, 500),
    }
    assert billing.FREE_LIMITS == (3, 1)
    assert billing.MONITOR_LIMITS == {"design_partner": 2, "platform": 10, "enterprise": 50}


def test_entitlements_match_all_published_plan_quotas():
    for plan, (runs, tables) in billing.PLAN_LIMITS.items():
        tx = ScopeTransaction(plan)
        assert billing.limits(tx, uuid4()) == (runs, tables)
        assert billing.monitor_limit(tx, uuid4()) == billing.MONITOR_LIMITS[plan]
    free = ScopeTransaction("design_partner", status="canceled")
    assert billing.limits(free, uuid4()) == billing.FREE_LIMITS
    assert billing.monitor_limit(free, uuid4()) == 1


class ScopeTransaction:
    def __init__(self, plan, status="active", past_due_ends_at=None):
        self.account = {"plan": plan, "status": status, "past_due_ends_at": past_due_ends_at}
        self.scope = None

    def execute(self, statement, params):
        if "FROM billing_accounts" in statement:
            return SimpleNamespace(fetchone=lambda: self.account)
        if "SELECT bucket,prefix FROM workspace_plan_scopes" in statement:
            return SimpleNamespace(fetchone=lambda: self.scope)
        if "INSERT INTO workspace_plan_scopes" in statement:
            self.scope = {"bucket": params[1], "prefix": params[2]}
            return SimpleNamespace()
        return SimpleNamespace(fetchone=lambda: None)


def test_design_partner_scope_is_bound_once_and_enforced():
    tx = ScopeTransaction("design_partner")
    workspace = uuid4()
    first = Scope(bucket="customer-lake", prefix="warehouse/events")
    same = Scope(bucket="customer-lake", prefix="warehouse/events/")
    other = Scope(bucket="customer-lake", prefix="warehouse/archive")

    enforce_design_partner_scope(tx, workspace, first)
    enforce_design_partner_scope(tx, workspace, same)

    assert tx.scope == {"bucket": "customer-lake", "prefix": "warehouse/events/"}
    try:
        enforce_design_partner_scope(tx, workspace, other)
    except PlanScopeExceeded as error:
        assert "one Iceberg S3 bucket prefix" in str(error)
    else:
        raise AssertionError("a second Design Partner prefix was accepted")


def test_other_plans_do_not_bind_a_single_prefix():
    tx = ScopeTransaction("platform")
    workspace = uuid4()

    enforce_design_partner_scope(tx, workspace, Scope(bucket="customer-lake", prefix="one"))
    enforce_design_partner_scope(tx, workspace, Scope(bucket="customer-lake", prefix="two"))

    assert tx.scope is None


def test_design_partner_scope_remains_bound_during_past_due_grace():
    deadline = datetime.now(UTC).replace(microsecond=0) + timedelta(hours=1)
    tx = ScopeTransaction("design_partner", status="past_due", past_due_ends_at=deadline)
    existing = {"bucket": "customer-lake", "prefix": "warehouse/events/"}
    tx.scope = existing

    with pytest.raises(PlanScopeExceeded):
        enforce_design_partner_scope(tx, uuid4(), Scope(bucket="customer-lake", prefix="warehouse/archive"))
    assert tx.scope == existing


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
