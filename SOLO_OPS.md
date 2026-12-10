# Solo-founder operations

## Fifteen-minute daily check

| Minutes | Action |
| --- | --- |
| 0–3 | Check API readiness, web uptime, and the latest successful protected acceptance run. A sandbox success only proves the synthetic path. |
| 3–6 | Look for oldest queued/running jobs, recoveries, and Redis or database failures. Separate job errors from catalog coverage alerts. |
| 6–9 | Review storage leaks, retention drift, and proof cases moving to inconclusive. Prioritize failures affecting deadlines. |
| 9–12 | Review new workspace activation and support. Track first successful scan, next scan, and trial-to-paid movement in the billing dashboard. |
| 12–15 | Review failed provider deliveries, usage caps, backup freshness, and today's customer follow-up. |

```sh
docker compose ps
docker compose logs --tail=100 api worker scheduler
docker compose exec worker celery -A iceberg_ledger.worker:queue inspect active
docker compose exec worker celery -A iceberg_ledger.worker:queue inspect ping
```

A PostgreSQL run row is authoritative. The scheduler dispatches queued work on its next 30-second tick, and resets running jobs stale for eight minutes. Each worker claim has an attempt token, so older attempts cannot overwrite a newer completion. Redis visibility timeout is 15 minutes. After a stop, restart the worker and scheduler, confirm readiness, and check the existing run again. For transient outages use `docker compose restart worker scheduler`. Avoid clearing Redis or changing a failed proof to verified. Keep failed runs for triage. Allow intake to fail closed if Redis rate limits are unavailable in production.

## Customer onboarding

1. Send the sandbox and paper trail example. Ask the customer to run the Inspector on a dedicated nonproduction prefix first.
2. Agree on catalog ownership, metadata visibility, bucket versioning, replicas, expected retention behavior and evidence ownership. Capture a known-positive and known-negative target.
3. Start with a metadata-only ZIP and confirm acceptable metadata fields and the pilot's retention period. Approve where the customer stores signed artifacts.
4. Review the role's ExternalId and read-only policy with the customer for a live monitor. Run a before/after proof and review any inconclusive reason together.
5. Review cost numbers against storage-class rates and actual billing. Record time spent on setup and review, rather than forecasting savings as observed.
6. Add reviewers, generate scoped API keys, schedule a monitored scope, and review the first drift alert together.
7. A paid subscription requires provider sandbox validation, appropriate invoice paperwork and customer's purchasing approval.

## Recovery and key rotation

Export the signed report and provenance ZIP before a customer retention purge or namespace move. Perform PostgreSQL restore drills and compare receipt and report fingerprints. Rotate Ed25519 keys through the managed secret store, then add retired public keys to the historical trust set. Publish the public key change out of band for offline auditors. Revoke a leaked API key immediately and review its workspace's activity. Retain logs without raw request bodies, credentials, row data or full object paths.
