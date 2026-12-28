import hashlib
import logging
import os
import traceback
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import redis
from botocore.exceptions import (
    ClientError,
    HTTPClientError,
    NoCredentialsError,
    PartialCredentialsError,
)
from botocore.exceptions import ConnectionError as CloudConnectionError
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
from .connectors import GlueScopeCoverageError
from .db import transaction
from .engine import analyze
from .live import CaptureConfig, captured
from .model import AnalysisOptions
from .signing import key_from_env, sign

logger = logging.getLogger(__name__)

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
    beat_schedule={
        "recover-and-dispatch": {"task": "ledger.recover", "schedule": 30},
        "deliver-alert-notifications": {"task": "ledger.deliver_alerts", "schedule": 30},
    },
)


def coverage_complete(payload):
    """A finished analysis can still have incomplete observation coverage."""
    if not isinstance(payload, dict) or payload.get("coverageIssues"):
        return False
    options = payload.get("options", {})
    if not isinstance(options, dict) or options.get("lifecycle_pending", False):
        return False
    lifecycle = payload.get("lifecycleContext")
    if lifecycle is None:
        return True
    if not isinstance(lifecycle, dict) or lifecycle.get("schema") != "bergscope/lifecycle-context-v1":
        return False
    return (
        isinstance(lifecycle.get("lifecycle"), dict)
        and lifecycle["lifecycle"].get("status") in {"present", "present_empty", "absent"}
        and lifecycle.get("inventoryCoverage") == "complete"
        and lifecycle.get("observationsStable") is True
    )


def lifecycle_coverage_issue(payload):
    """Return a safe operator-facing reason when live lifecycle context is incomplete."""
    lifecycle = payload.get("lifecycleContext")
    if lifecycle is None or coverage_complete({
        "coverageIssues": [], "options": {}, "lifecycleContext": lifecycle,
    }):
        return None
    if isinstance(lifecycle, dict):
        lifecycle_summary = lifecycle.get("lifecycle")
        lifecycle_status = lifecycle_summary.get("status") if isinstance(lifecycle_summary, dict) else None
        if lifecycle_status == "unavailable":
            return "Lifecycle configuration could not be read"
        if lifecycle.get("inventoryCoverage") != "complete":
            return "Inventory coverage was incomplete"
        if lifecycle.get("observationsStable") is not True:
            return "Inventory changed during capture"
    return "Lifecycle evidence context was incomplete"


@queue.task(name="ledger.run", bind=True, max_retries=2)
def run_scan(self, workspace, run_id):
    workspace, run_id, attempt = UUID(workspace), UUID(run_id), uuid4()
    with transaction(workspace) as tx:
        job = tx.execute(
            """UPDATE runs SET status='running', changed_at=now(), attempt_token=%s
               WHERE workspace_id=%s AND id=%s AND status='queued'
                 AND (retry_after IS NULL OR retry_after<=now())
               RETURNING kind,bundle,config,monitor_id,retry_count""", (attempt, workspace, run_id),
        ).fetchone()
    if not job:
        return
    try:
        lifecycle_context = None
        if job["kind"] == "offline":
            data = bytes(job["bundle"])
            options = AnalysisOptions.model_validate(job["config"] or {})
        else:
            configuration = CaptureConfig.model_validate(job["config"])
            options = configuration.options
            data, lifecycle_context = captured(workspace, configuration, True)
        bundle = read_bundle(data)
        with transaction(workspace) as tx:
            _, table_limit = limits(tx, workspace)
        check_table_limit(bundle, table_limit)
        payload = analyze(bundle, options)
        if lifecycle_context is not None:
            payload["lifecycleContext"] = lifecycle_context
        report = sign(payload, key_from_env())
        with transaction(workspace) as tx:
            updated = tx.execute(
                """UPDATE runs SET status='completed', changed_at=now(), report=%s, bundle=%s
                   WHERE workspace_id=%s AND id=%s AND attempt_token=%s""",
                (Jsonb(report), data, workspace, run_id, attempt),
            )
            if not updated.rowcount:
                return
            tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'scan_completed')", (workspace,))
            payload = report["payload"]
            if coverage_complete(payload):
                tx.execute("INSERT INTO telemetry(workspace_id,name) VALUES (%s,'scan_coverage_complete')",
                           (workspace,))
            if os.environ.get("STRIPE_USAGE_METER_ENABLED") == "true":
                tx.execute("INSERT INTO meter_outbox(workspace_id,run_id) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                           (workspace, run_id))
            if job["monitor_id"]:
                record_monitor(tx, workspace, run_id, job["monitor_id"], report["payload"])
    # Missing hosted credentials cannot recover by retrying the same task.
    # Fail immediately so the workspace shows the actionable identity error
    # instead of waiting through transient-error backoff.
    except (CloudConnectionError, HTTPClientError, TimeoutError, ConnectionError):
        if not schedule_retry(workspace, run_id, attempt, job["retry_count"]):
            fail_run(workspace, run_id, attempt, "CloudServiceUnavailable")
    except (
        NoCredentialsError, PartialCredentialsError, ValueError, KeyError,
        OSError, RuntimeError, TypeError, EOFError,
    ) as error:
        logger.error("Scan worker failed run_id=%s error_type=%s traceback=%s", run_id,
                     type(error).__name__, "".join(traceback.format_tb(error.__traceback__)))
        category = (str(error) if isinstance(error, GlueScopeCoverageError) or
                    isinstance(error, ValueError) and "Iceberg tables" in str(error)
                    else type(error).__name__)
        fail_run(workspace, run_id, attempt, category)
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "")
        if code in {"AccessDenied", "AccessDeniedException", "403", "UnauthorizedOperation"}:
            fail_run(workspace, run_id, attempt, "CloudAccessDenied")
        elif code in {"NoSuchBucket", "NoSuchKey", "NotFound", "404", "EntityNotFoundException"}:
            fail_run(workspace, run_id, attempt, "CloudResourceMissing")
        elif code in {"ExpiredToken", "ExpiredTokenException", "InvalidClientTokenId"}:
            fail_run(workspace, run_id, attempt, "CloudCredentialsExpired")
        elif not schedule_retry(workspace, run_id, attempt, job["retry_count"]):
            fail_run(workspace, run_id, attempt, "CloudServiceUnavailable")
    except Exception as error:  # noqa: BLE001 - persist bounded retries for unexpected worker failures
        logger.error("Scan worker failed run_id=%s error_type=%s traceback=%s", run_id,
                     type(error).__name__, "".join(traceback.format_tb(error.__traceback__)))
        if not schedule_retry(workspace, run_id, attempt, job["retry_count"]):
            fail_run(workspace, run_id, attempt, type(error).__name__)


def schedule_retry(workspace, run_id, attempt, retry_count):
    """Persist a bounded retry for recovery to dispatch when due."""
    if retry_count >= 2:
        return False
    delay = 15 * (retry_count + 1)
    with transaction(workspace) as tx:
        tx.execute("""UPDATE runs SET status='queued', changed_at=now(), retry_count=retry_count+1,
                      retry_after=now() + (%s * interval '1 second')
                      WHERE workspace_id=%s AND id=%s AND attempt_token=%s""",
                   (delay, workspace, run_id, attempt))
    return True


def fail_run(workspace, run_id, attempt, category):
    if category in {"NoCredentialsError", "PartialCredentialsError"}:
        error_message = ("Bergscope could not authenticate to AWS STS with its hosted AWS identity, so this live scan "
                         "did not complete. Contact support to confirm hosted AWS access, or create an offline bundle "
                         "with the Inspector CLI.")
    elif category in CLOUD_FAILURE_MESSAGES:
        error_message = CLOUD_FAILURE_MESSAGES[category]
    else:
        error_message = (category if category.startswith(("Capture contains ", "A Glue Iceberg table ",
                                                         "A Glue table overlaps ")) else
                         f"Scan failed ({category}). Check scope, read access and bundle format.")
    with transaction(workspace) as tx:
        tx.execute("""UPDATE runs SET status='failed', changed_at=now(), error=%s
                      WHERE workspace_id=%s AND id=%s AND attempt_token=%s""",
                   (error_message, workspace, run_id, attempt))
        alert = tx.execute(
            """INSERT INTO alerts(workspace_id,run_id,kind,detail)
               SELECT workspace_id,id,'scan_failed',%s FROM runs
               WHERE workspace_id=%s AND id=%s AND monitor_id IS NOT NULL AND attempt_token=%s
               ON CONFLICT DO NOTHING
               RETURNING run_id""", (Jsonb({"category": category}), workspace, run_id, attempt),
        ).fetchone()
        if alert:
            monitor = tx.execute("SELECT monitor_id FROM runs WHERE workspace_id=%s AND id=%s",
                                 (workspace, run_id)).fetchone()
            if monitor and monitor["monitor_id"]:
                record_incident(tx, workspace, monitor["monitor_id"], run_id, "scan_failed")


CLOUD_FAILURE_MESSAGES = {
    "CloudAccessDenied": "Cloud access was denied. Check the role trust policy and scoped read-only permissions, "
                         "then run the connection check before retrying.",
    "CloudResourceMissing": "A configured cloud resource was not found. Check the bucket, region, catalog and "
                            "metadata paths, then run the connection check.",
    "CloudCredentialsExpired": "Cloud credentials were rejected or expired. Check the configured role and "
                               "hosted identity, then run the connection check.",
    "CloudServiceUnavailable": "The cloud service could not complete the scan after retries. Check service "
                               "availability and retry the scan later.",
}


def policy_changes(previous, current):
    """Summarize observed policy changes without treating a missing table as a deletion."""
    changes = []
    for table in sorted(previous.keys() & current.keys()):
        before, after = previous[table], current[table]
        if before == after or not isinstance(before, dict) or not isinstance(after, dict):
            continue
        if before.get("tableUuid") != after.get("tableUuid"):
            changes.append({"table": table, "field": "tableUuid", "before": before.get("tableUuid"),
                            "after": after.get("tableUuid")})
            continue
        for section in ("properties", "refs"):
            old, new = before.get(section), after.get(section)
            if not isinstance(old, dict) or not isinstance(new, dict):
                continue
            for key in sorted(old.keys() | new.keys()):
                if old.get(key) != new.get(key):
                    changes.append({"table": table, "field": section + "." + key,
                                    "before": old.get(key), "after": new.get(key)})
    return changes


def record_monitor(tx, workspace, run_id, monitor_id, payload):
    monitor = tx.execute("SELECT last_policy,storage_alert_min_bytes FROM monitors WHERE workspace_id=%s AND id=%s FOR UPDATE",
                         (workspace, monitor_id)).fetchone()
    previous = monitor["last_policy"]
    minimum = monitor.get("storage_alert_min_bytes", 0)
    policy = payload["policy"]
    alerts = []
    coverage_issues = list(payload["coverageIssues"])
    if payload.get("options", {}).get("lifecycle_pending", False) and "Lifecycle processing is pending" not in coverage_issues:
        coverage_issues.append("Lifecycle processing is pending")
    lifecycle_issue = lifecycle_coverage_issue(payload)
    if lifecycle_issue and lifecycle_issue not in coverage_issues:
        coverage_issues.append(lifecycle_issue)
    if coverage_issues:
        alerts.append(("coverage", {"issues": coverage_issues}))
    else:
        if previous is not None:
            changed = sorted(key for key in previous.keys() | policy.keys() if previous.get(key) != policy.get(key))
            if changed:
                details = policy_changes(previous, policy)
                alerts.append(("policy_drift", {"tables": changed[:100], "tableCount": len(changed),
                                                "changes": details[:100], "changeCount": len(details),
                                                "newlyObserved": sorted(policy.keys() - previous.keys())[:100],
                                                "noLongerObserved": sorted(previous.keys() - policy.keys())[:100]}))
        tx.execute("UPDATE monitors SET last_policy=%s WHERE workspace_id=%s AND id=%s",
                   (Jsonb(policy), workspace, monitor_id))
    candidate_bytes = payload["summary"]["wastedBytes"]
    if candidate_bytes and candidate_bytes >= minimum:
        alerts.append(("storage_leak", {**payload["summary"], "alertMinimumBytes": minimum}))
    if payload["summary"]["danglingReferences"]:
        alerts.append(("missing_referenced_object", {"paths": payload["danglingReferences"][:100]}))
    if any(item["status"] == "Retained / Leaked" for item in payload["proof"]):
        alerts.append(("deletion_retained", {"targets": len(payload["proof"])}))
    alert_kinds = {kind for kind, _ in alerts}
    for kind, detail in alerts:
        tx.execute("INSERT INTO alerts(workspace_id,run_id,kind,detail) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                   (workspace, run_id, kind, Jsonb(detail)))
        record_incident(tx, workspace, monitor_id, run_id, kind)
    # A successful observation that no longer sees a condition closes its open
    # incident. Failed/partial captures never resolve prior evidence.
    if coverage_complete(payload):
        # A threshold may suppress a still-observed condition. Do not mark its
        # existing incident resolved until a complete scan observes zero bytes.
        resolution_exclusions = alert_kinds | ({"storage_leak"} if candidate_bytes else set())
        tx.execute(
            """UPDATE alert_incidents SET status='resolved',resolved_at=now()
               WHERE workspace_id=%s AND monitor_id=%s AND status IN ('open','acknowledged')
                 AND NOT (kind = ANY(%s))""",
            (workspace, monitor_id, sorted(resolution_exclusions)),
        )


def record_incident(tx, workspace, monitor_id, run_id, kind):
    """Append one monitor observation to a durable, customer-reviewable incident."""
    existing_event = tx.execute(
        "SELECT incident_id FROM alert_incident_events WHERE workspace_id=%s AND run_id=%s AND kind=%s",
        (workspace, run_id, kind),
    ).fetchone()
    if existing_event:
        return False

    # Serializing on the monitor row makes incident open/reopen transitions
    # deterministic when a worker retries or two scheduled tasks overlap.
    tx.execute("SELECT id FROM monitors WHERE workspace_id=%s AND id=%s FOR UPDATE", (workspace, monitor_id))
    # Recheck after acquiring the lock: another retry for this run may have
    # inserted the event while this transaction waited on the monitor row.
    existing_event = tx.execute(
        "SELECT incident_id FROM alert_incident_events WHERE workspace_id=%s AND run_id=%s AND kind=%s",
        (workspace, run_id, kind),
    ).fetchone()
    if existing_event:
        return False
    incident = tx.execute(
        """SELECT id FROM alert_incidents
           WHERE workspace_id=%s AND monitor_id=%s AND kind=%s AND status IN ('open','acknowledged')
           FOR UPDATE""",
        (workspace, monitor_id, kind),
    ).fetchone()
    created = incident is None
    if created:
        incident_id = uuid4()
        tx.execute(
            """INSERT INTO alert_incidents(id,workspace_id,monitor_id,kind,latest_run_id)
               VALUES (%s,%s,%s,%s,%s)""",
            (incident_id, workspace, monitor_id, kind, run_id),
        )
    else:
        incident_id = incident["id"]
        tx.execute(
            """UPDATE alert_incidents
               SET last_seen_at=now(),occurrence_count=occurrence_count+1,latest_run_id=%s
               WHERE workspace_id=%s AND id=%s""",
            (run_id, workspace, incident_id),
        )
    tx.execute(
        """INSERT INTO alert_incident_events(workspace_id,incident_id,run_id,kind)
           VALUES (%s,%s,%s,%s) ON CONFLICT(workspace_id,run_id,kind) DO NOTHING""",
        (workspace, incident_id, run_id, kind),
    )
    if created:
        tx.execute("UPDATE alert_incidents SET first_seen_at=now(),last_seen_at=now() WHERE workspace_id=%s AND id=%s",
                   (workspace, incident_id))
        queue_alert_deliveries(tx, workspace, run_id, kind)
    return created


def queue_alert_deliveries(tx, workspace, run_id, kind):
    tx.execute(
        """INSERT INTO alert_deliveries(id,workspace_id,run_id,kind,user_id)
           SELECT gen_random_uuid(),a.workspace_id,a.run_id,a.kind,p.user_id
           FROM alerts a
           JOIN notification_preferences p
             ON p.workspace_id=a.workspace_id AND p.email_alerts
           JOIN memberships m ON m.workspace_id=p.workspace_id AND m.user_id=p.user_id
           WHERE a.workspace_id=%s AND a.run_id=%s AND a.kind=%s
           ON CONFLICT(workspace_id,run_id,kind,user_id) DO NOTHING""",
        (workspace, run_id, kind),
    )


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
            except PlanScopeExceeded as error:
                # Preserve the blocked attempt without charging or dispatching.
                run_id = uuid4()
                tx.execute(
                    """INSERT INTO runs(workspace_id,id,monitor_id,kind,status,config,error)
                       VALUES (%s,%s,%s,'monitor','failed',%s,%s)""",
                    (workspace, run_id, monitor["id"], Jsonb(monitor["config"]), str(error)),
                )
                tx.execute(
                    """INSERT INTO alerts(workspace_id,run_id,kind,detail)
                       VALUES (%s,%s,'plan_limit',%s) ON CONFLICT DO NOTHING""",
                    (workspace, run_id, Jsonb({"reason": "plan_scope_mismatch", "message": str(error)})),
                )
                record_incident(tx, workspace, monitor["id"], run_id, "plan_limit")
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
                record_incident(tx, workspace, monitor["id"], run_id, "plan_limit")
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
                             AND (retry_after IS NULL OR retry_after<=now())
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


@queue.task(name="ledger.deliver_alerts")
def deliver_alert_notifications():
    """Send opted-in workspace alerts with a tenant-scoped, retryable outbox."""
    api_key = os.environ.get("RESEND_API_KEY")
    sender = os.environ.get("EMAIL_FROM")
    if not api_key or not sender:
        return {"sent": 0, "disabled": True}

    with transaction() as tx:
        workspaces = tx.execute("SELECT id FROM workspaces ORDER BY id").fetchall()
    sent = failed = pending = cancelled = 0
    for item in workspaces:
        workspace = item["id"]
        try:
            with transaction(workspace) as tx:
                rows = tx.execute(
                    """WITH due AS (
                         SELECT d.id,d.kind,u.email,w.name,a.created_at
                         FROM alert_deliveries d
                         JOIN users u ON u.id=d.user_id
                         JOIN alerts a ON a.workspace_id=d.workspace_id AND a.run_id=d.run_id AND a.kind=d.kind
                         JOIN workspaces w ON w.id=d.workspace_id
                         JOIN notification_preferences p
                           ON p.workspace_id=d.workspace_id AND p.user_id=d.user_id AND p.email_alerts
                         WHERE d.workspace_id=%s
                           AND ((d.status='pending' AND d.next_attempt_at<=now())
                             OR (d.status='sending' AND d.claimed_at<now()-interval '5 minutes'))
                         ORDER BY d.created_at FOR UPDATE OF d SKIP LOCKED LIMIT 20
                       )
                       UPDATE alert_deliveries d
                       SET status='sending',attempt_count=d.attempt_count+1,claimed_at=now(),last_error=NULL
                       FROM due
                       WHERE d.id=due.id
                       RETURNING d.id,d.user_id,d.kind,d.attempt_count,due.email,due.name,due.created_at""",
                    (workspace,),
                ).fetchall()
        except Exception as error:  # noqa: BLE001 - isolate notification failures by tenant
            pending += 1
            log.error("Alert delivery claim failed for workspace %s (%s)", workspace, type(error).__name__)
            continue
        for row in rows:
            with transaction(workspace) as tx:
                preference = tx.execute(
                    "SELECT email_alerts FROM notification_preferences WHERE workspace_id=%s AND user_id=%s",
                    (workspace, row["user_id"]),
                ).fetchone()
                if not preference or not preference["email_alerts"]:
                    tx.execute(
                        """UPDATE alert_deliveries SET status='cancelled',claimed_at=NULL,
                                  last_error='Member disabled email alerts'
                           WHERE workspace_id=%s AND id=%s AND status='sending'""",
                        (workspace, row["id"]),
                    )
                    cancelled += 1
                    continue
            label = row["kind"].replace("_", " ")
            origin = os.environ.get("APP_ORIGIN", "https://bergscope.com").rstrip("/")
            text = (
                f"Bergscope detected a workspace alert: {label}.\n\n"
                f"Workspace: {row['name']}\n"
                f"Observed: {row['created_at'].astimezone(UTC).isoformat()}\n\n"
                f"Open your workspace to review the evidence: {origin}/workspace\n\n"
                "This message contains no object paths or source metadata. You can change alert email settings in your workspace."
            )
            try:
                response = httpx.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json",
                             "Idempotency-Key": "bergscope-alert-" + str(row["id"])},
                    json={"from": sender, "to": [row["email"]], "subject": f"Bergscope alert: {label}", "text": text},
                    timeout=10,
                )
                response.raise_for_status()
            except httpx.HTTPError as error:
                status_code = error.response.status_code if error.response is not None else None
                provider_code = None
                if error.response is not None and status_code == 409:
                    try:
                        body = error.response.json()
                        if isinstance(body, dict):
                            provider_code = body.get("name") or body.get("code") or body.get("type")
                    except ValueError:
                        pass
                # Resend uses 409 for both a terminal payload/key conflict and a
                # safe-to-retry concurrent request with the same idempotency key.
                retryable = (
                    status_code is None or status_code == 429 or status_code >= 500
                    or provider_code == "concurrent_idempotent_requests"
                )
                attempt = row["attempt_count"]
                terminal = not retryable or attempt >= 8
                delay = min(3600, 15 * (2 ** min(attempt - 1, 8)))
                with transaction(workspace) as tx:
                    tx.execute(
                        """UPDATE alert_deliveries
                           SET status=%s,next_attempt_at=%s,claimed_at=NULL,last_error=%s
                           WHERE workspace_id=%s AND id=%s AND status='sending'""",
                        ("failed" if terminal else "pending",
                         datetime.now(UTC) + timedelta(seconds=delay),
                         f"Email provider returned HTTP {status_code}" if status_code else "Email provider unavailable",
                         workspace, row["id"]),
                    )
                if terminal:
                    failed += 1
                else:
                    pending += 1
                continue
            with transaction(workspace) as tx:
                tx.execute(
                    """UPDATE alert_deliveries SET status='sent',sent_at=now(),claimed_at=NULL
                       WHERE workspace_id=%s AND id=%s AND status='sending'""",
                    (workspace, row["id"]),
                )
            sent += 1
    return {"sent": sent, "failed": failed, "pending": pending, "cancelled": cancelled, "disabled": False}
