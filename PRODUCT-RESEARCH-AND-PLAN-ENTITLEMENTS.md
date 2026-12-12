# Bergscope product research and subscription entitlements

**Reviewed:** 2026-12-12
**Purpose:** Ground the product direction and make the published subscription caps enforceable.

## Product position

Bergscope should stay focused on evidence for Apache Iceberg storage accountability: connect catalog metadata to observed object versions, explain what the inspection can establish, and produce signed workpapers that another reviewer can verify. The defensible product distinction is the bounded, read-only evidence path. Iceberg already provides procedures such as `expire_snapshots` and `remove_orphan_files` for maintenance; the latter supports a dry run before removal. AWS guidance likewise describes orphan cleanup and cloud-native monitoring. Bergscope complements those systems by helping a team review and preserve evidence before it decides whether to run a destructive cleanup procedure. It should not claim to replace Iceberg maintenance, cloud billing, or an auditor.

## Subscription package contract

| Tier | Monthly evidence runs | Iceberg tables per capture | Scheduled monitors | Additional stated service |
|---|---:|---:|---:|---|
| Design Partner — $299/month | 10 | 25 | 2 | One Iceberg scope; onboarding feedback during MVP development; scope agreed jointly |
| Platform — $499/month | 30 | 100 | 10 | Read-only storage reconciliation; signed, replayable deletion workpapers |
| Enterprise — $1,499/month | 150 | 500 | 50 | Scoped catalog onboarding review and enterprise support |

The backend is the source of truth for caps. Monthly run limits are checked when a run is queued; monitor creation is capped; bundle validation counts distinct non-baseline `(catalog, namespace, table)` identities; per-capture limits are checked before an offline upload is queued and after a live capture is normalized. The workspace billing summary now displays the same run, table, and monitor entitlements. Dodo live product descriptions were aligned to these quantities and inclusions; prices and product availability were not changed.

## Research findings and next product work

1. **Evidence provenance and coverage:** show which catalog metadata and object listings support each finding, plus what was unavailable or excluded. A reader should be able to distinguish “not observed” from “proven absent.”
2. **Review before cleanup:** provide a dry-run oriented, exportable review packet with scope, lineage, retention context, confidence/limitations, and a human approval step. Keep any deletion execution outside Bergscope until it has a separate, carefully scoped safety design.
3. **Operational usefulness:** monitor policy/snapshot drift and surface actionable deltas with bounded schedules, run history, and alerts. The existing monitor flow covers a basic version; validate delivery, retries, ownership, and pause/resume with design partners before marketing it as production-grade alerting.
4. **Trust and interoperability:** keep reports independently verifiable, make exports portable, document signature-key rotation and verification, and ensure offline bundles work without cloud credentials. The CLI and public verifier are natural open-source trust surfaces.
5. **Packaging:** sell scope and review throughput, not vague “AI” features. Keep the numeric limits identical in the app, API, checkout copy, docs, and support process. Collect evidence of actual usage before adding storage-volume, team-seat, or SLA promises.

## Evidence and source links

- [Apache Iceberg Spark procedures](https://iceberg.apache.org/docs/latest/spark-procedures/) — snapshot expiration and orphan-file removal procedures, including dry-run behavior.
- [AWS best practices for Apache Iceberg storage](https://docs.aws.amazon.com/prescriptive-guidance/latest/apache-iceberg-on-aws/best-practices-storage.html) — storage maintenance and orphan-file cleanup considerations.
- [AWS monitoring guidance for Apache Iceberg](https://docs.aws.amazon.com/prescriptive-guidance/latest/apache-iceberg-on-aws/monitoring.html) — cloud-native monitoring options and operational context.

These sources support product positioning and workflow design. They do not prove customer demand, savings, safety for a particular lake, or commercial differentiation. Validate willingness to pay and plan fit with design partners using real customer metadata only under an agreed scope.

## Verification performed

- Python regression suite: 30 passed on 2026-12-12.
- Web lint and TypeScript checks: passed on 2026-12-12.
- Dodo dashboard: all three live product descriptions show the aligned tier quantities after save.
- No live charge was made. The authenticated app-to-Dodo checkout and actual webhook delivery still need a disposable test workspace and provider event test; see [GEO-AUDIT-REPORT.md](GEO-AUDIT-REPORT.md).
