import hashlib
import logging
import os
from uuid import UUID, uuid4

import redis
from celery import Celery
from psycopg.types.json import Jsonb

from .billing import (
    PlanScopeExceeded,
    charge_run,
    check_table_limit,
    enforce_design_partner_scope,
    limits,
    store_meter_event,
)
from .bundle import read_bundle
from .db import transaction
from .engine import analyze
from .live import CaptureConfig, captured
from .model import AnalysisOptions
from .signing import key_from_env, sign

log = logging.getLogger(__name__)
_instance = hashlib.sha256(os.environ.get("APP_ORIGIN", "").encode()).hexdigest()[:16]
WORKER_HEARTBEAT_KEY = f"ledger:worker:recovery:{_instance}"
queue = Celery("ledger", broker=os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
queue.conf.update(
    task_ignore_result=True, task_serializer="json", accept_content=["json"], task_acks_late=True,
    task_reject_on_worker_lost=True, worker_prefetch_multiplier=1, broker_connection_retry_on_startup=True,
    # Redis Insights showed the free-tier budget was dominated by idle BRPOP
    # reads from this worker. A 10s blocking pop cuts empty-queue polls while
    # still waking immediately when a task is enqueued.
    broker_transport_options={"visibility_timeout": 900, "polling_interval": 10},
    task_time_limit=330, task_soft_time_limit=300,
    beat_schedule={"recover-and-dispatch": {"task": "ledger.recover", "schedule": 30}},
)


@queue.task(name="ledger.run", bind=True, max_retries=2)
def run_scan(self, workspace, run_id):
    workspace, run_id, attempt = UUID(workspace), UUID(run_id), uuid4()
    with transaction(workspace) as tx:
        job = tx.execute(
            """UPDATE runs SET status='running', changed_at=now(), attempt_token=%s
               WHERE workspace_id=%s AND id=%s AND status='queued'
               RETURNING kind,bundle,config,monitor_id""", (attempt, workspace, run_id),
        ).fetchone()
    if not job:
        return
    try:
        if job["kind"] == "offline":
            data = bytes(job["bundle"])
            options = AnalysisOptions.model_validate(job["config"] or {})
        else:
            configuration = CaptureConfig.model_validate(job["config"])
            options = configuration.options
            data = captured(workspace, configuration)
        bundle = read_bundle(data)
        with transaction(workspace) as tx:
            _, table_limit = limits(tx, workspace)
        check_table_limit(bundle, table_limit)
        report = sign(analyze(bundle, options), key_from_env())
        with transaction(workspace) as tx:
            updated = tx.execute(
                """UPDATE runs SET status='completed', changed_at=now(), report=%s, bundle=%s
                   WHERE workspace_id=%s AND id=%s AND attempt_token=%s""",
                (Jsonb(report), data, workspace, run_id, attempt),
            )
            if not updated.rowcount:
                return
            tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'scan_completed')", (workspace,))
            if os.environ.get("STRIPE_USAGE_METER_ENABLED") == "true":
                tx.execute("INSERT INTO meter_outbox(workspace_id,run_id) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                           (workspace, run_id))
            if job["monitor_id"]:
                record_monitor(tx, workspace, run_id, job["monitor_id"], report["payload"])
    except (ValueError, KeyError, OSError, RuntimeError, TypeError, EOFError) as error:
        category = (str(error) if isinstance(error, ValueError) and "Iceberg tables" in str(error)
                    else type(error).__name__)
        fail_run(workspace, run_id, attempt, category)
    except Exception as error:
        if self.request.retries < 2:
            with transaction(workspace) as tx:
                tx.execute("""UPDATE runs SET status='queued', changed_at=now()
                              WHERE workspace_id=%s AND id=%s AND attempt_token=%s""",
                           (workspace, run_id, attempt))
            raise self.retry(countdown=15 * (self.request.retries + 1)) from error
        fail_run(workspace, run_id, attempt, type(error).__name__)


def fail_run(workspace, run_id, attempt, category):
    error_message = (category if category.startswith("Capture contains ") else
                     f"Scan failed ({category}). Check scope, read access and bundle format.")
    with transaction(workspace) as tx:
        tx.execute("""UPDATE runs SET status='failed', changed_at=now(), error=%s
                      WHERE workspace_id=%s AND id=%s AND attempt_token=%s""",
                   (error_message, workspace, run_id, attempt))
        tx.execute(
            """INSERT INTO alerts(workspace_id,run_id,kind,detail)
               SELECT workspace_id,id,'scan_failed',%s FROM runs
               WHERE workspace_id=%s AND id=%s AND monitor_id IS NOT NULL AND attempt_token=%s
               ON CONFLICT DO NOTHING""", (Jsonb({"category": category}), workspace, run_id, attempt),
        )


def record_monitor(tx, workspace, run_id, monitor_id, payload):
    previous = tx.execute("SELECT last_policy FROM monitors WHERE workspace_id=%s AND id=%s FOR UPDATE",
                          (workspace, monitor_id)).fetchone()["last_policy"]
    policy = payload["policy"]
    alerts = []
    if payload["coverageIssues"]:
        alerts.append(("coverage", {"issues": payload["coverageIssues"]}))
    else:
        if previous is not None:
            changed = sorted(key for key in previous.keys() | policy.keys() if previous.get(key) != policy.get(key))
            if changed:
                alerts.append(("policy_drift", {"tables": changed}))
        tx.execute("UPDATE monitors SET last_policy=%s WHERE workspace_id=%s AND id=%s",
                   (Jsonb(policy), workspace, monitor_id))
    if payload["summary"]["wastedBytes"]:
        alerts.append(("storage_leak", payload["summary"]))
    if payload["summary"]["danglingReferences"]:
        alerts.append(("missing_referenced_object", {"paths": payload["danglingReferences"][:100]}))
    if any(item["status"] == "Retained / Leaked" for item in payload["proof"]):
        alerts.append(("deletion_retained", {"targets": len(payload["proof"])}))
    for kind, detail in alerts:
        tx.execute("INSERT INTO alerts(workspace_id,run_id,kind,detail) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                   (workspace, run_id, kind, Jsonb(detail)))


@queue.task(name="ledger.recover")
def recover():
    with transaction() as tx:
        ids = tx.execute("SELECT id FROM workspaces ORDER BY id").fetchall()
        tx.execute("DELETE FROM sessions WHERE expires_at < now()")
        tx.execute("DELETE FROM invitations WHERE expires_at < now()")
    failures = 0
    for item in ids:
        workspace = item["id"]
        try:
            failures += recover_workspace(workspace)
        except Exception as error:  # noqa: BLE001 - isolate recovery failures by tenant
            failures += 1
            log.error("Scheduled recovery failed for workspace %s (%s)", workspace, type(error).__name__)
    heartbeat = "ok" if failures == 0 else f"degraded:{failures}"
    redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
                         socket_timeout=2, socket_connect_timeout=2).setex(
                             WORKER_HEARTBEAT_KEY, 120, heartbeat
                         )
    return {"workspaces": len(ids), "recovery_failures": failures}


def recover_workspace(workspace):
    """Recover one tenant's schedules and queued work without blocking others."""
    failures = 0
    with transaction(workspace) as tx:
        active = tx.execute(
            """UPDATE monitors SET next_run=now() + (schedule_hours * interval '1 hour')
               WHERE workspace_id=%s AND enabled AND next_run<=now() RETURNING id,config,next_run""", (workspace,),
        ).fetchall()
        for monitor in sorted(active, key=lambda entry: str(entry["id"])):
            try:
                enforce_design_partner_scope(
                    tx, workspace, monitor["config"]["scope"], bind_if_unset=False
                )
            except PlanScopeExceeded:
                # Keep the monitor enabled for visibility and recovery, but
                # do not run it outside the plan's single agreed prefix.
                continue
            if not charge_run(tx, workspace):
                # Keep quota-blocked scheduled attempts visible to workspace
                # operators without enqueueing work or consuming allowance.
                run_id = uuid4()
                retry_at = monitor["next_run"]
                message = (
                    "Monitor was not run because the monthly scan allowance is exhausted. "
                    f"Retry scheduled for {retry_at.isoformat()}."
                )
                tx.execute(
                    """INSERT INTO runs(workspace_id,id,monitor_id,kind,status,config,error)
                       VALUES (%s,%s,%s,'monitor','failed',%s,%s)""",
                    (workspace, run_id, monitor["id"], Jsonb(monitor["config"]), message),
                )
                tx.execute(
                    """INSERT INTO alerts(workspace_id,run_id,kind,detail)
                       VALUES (%s,%s,'plan_limit',%s) ON CONFLICT DO NOTHING""",
                    (workspace, run_id, Jsonb({
                        "reason": "monthly_run_allowance_reached",
                        "next_run_at": retry_at.isoformat(),
                    })),
                )
                continue
            tx.execute(
                """INSERT INTO runs(workspace_id,id,monitor_id,kind,status,config)
                   VALUES (%s,%s,%s,'monitor','queued',%s)""",
                (workspace, uuid4(), monitor["id"], Jsonb(monitor["config"])),
            )
        tx.execute("""UPDATE runs SET status='queued', attempt_token=NULL, changed_at=now()
                      WHERE workspace_id=%s AND status='running' AND changed_at < now()-interval '8 minutes'""",
                   (workspace,))
        jobs = tx.execute("""SELECT id FROM runs WHERE workspace_id=%s AND status='queued'
                             ORDER BY created_at LIMIT 30""", (workspace,)).fetchall()
        usage = tx.execute("""SELECT run_id FROM meter_outbox WHERE workspace_id=%s AND status='pending'
                              ORDER BY created_at LIMIT 30""", (workspace,)).fetchall()
    for job in jobs:
        try:
            run_scan.delay(str(workspace), str(job["id"]))
        except Exception as error:  # noqa: BLE001 - leave job queued for the next recovery pass
            failures += 1
            log.error("Queued scan dispatch failed for workspace %s (%s)", workspace, type(error).__name__)
    if os.environ.get("STRIPE_USAGE_METER_ENABLED") == "true":
        for entry in usage:
            try:
                sync_meter.delay(str(workspace), str(entry["run_id"]))
            except Exception as error:  # noqa: BLE001 - leave meter outbox pending for retry
                failures += 1
                log.error("Usage meter dispatch failed for workspace %s (%s)", workspace, type(error).__name__)
    return failures


@queue.task(name="ledger.meter")
def sync_meter(workspace, run_id):
    workspace, run_id = UUID(workspace), UUID(run_id)
    if os.environ.get("STRIPE_USAGE_METER_ENABLED") != "true":
        return
    with transaction(workspace) as tx:
        entry = tx.execute("""SELECT status FROM meter_outbox WHERE workspace_id=%s AND run_id=%s FOR UPDATE""",
                           (workspace, run_id)).fetchone()
        if not entry or entry["status"] != "pending":
            return
        store_meter_event(tx, workspace, run_id)
        tx.execute("UPDATE meter_outbox SET status='sent' WHERE workspace_id=%s AND run_id=%s", (workspace, run_id))
