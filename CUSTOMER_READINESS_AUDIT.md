# Bergscope customer readiness audit

**Reviewed:** 15 December 2026  
**Live target:** `https://bergscope.com`  
**Source baseline:** `main` at `7f94d47` (PR #4 merge)  
**Purpose:** distinguish observable production behavior from local/CI evidence and identify the next work that will improve customer outcomes.

## Current production checks

- All **24 URLs** in the live XML sitemap returned HTTP 200 in this pass. Direct checks also returned 200 for the home, product, pricing, docs, blog, events, calculator, contact, trust, verifier, workspace, signup, and legal routes.
- `/api/health` returned `{"status":"ready"}`. `/api/auth/providers` returned `{"github":true}`. These establish route/config responses only; they do not prove a full OAuth callback, healthy scheduled capture, or a paid entitlement transition.
- The public product HTML identifies Inspector 2.0; the docs identify 2.0 as current. The public price page exposes Design Partner, Platform, and Enterprise tiers. The live robot rules allow public crawling and exclude `/api/` and `/workspace/`.
- The public pages and synthetic report path remain usable without a Bergscope account. Synthetic outputs must not be treated as evidence about a customer's storage.

## Real-customer workflow assessment

| Workflow | Current evidence | Customer impact / remaining proof |
| --- | --- | --- |
| Discover and evaluate | Public routes, synthetic sandbox, calculator, sample reports, verifier, documentation, pricing, and sitemap respond. | Route health does not establish conversion or customer ROI. The published synthetic cost example is small relative to the monthly plan prices; qualify a real scope and quantify storage, review labor, and audit-preparation value before recommending a plan. |
| Capture AWS data | The server has a hosted-role flow and bounded preflight. The code requires Bergscope's own AWS caller identity before it can assume the customer's role. | Production caller identity and a real customer-source scan were not verified. This can block hosted live scans even when the customer role is correct. |
| Capture from customer environment | This change adds `iceberg-ledger submit`: local AWS capture, one scoped bundle upload, bounded status polling, verification of the report's fingerprint/signature, and local report output. It keeps AWS credentials with the customer and avoids requiring Bergscope's hosted AWS identity for that capture. | Code and mocked HTTP workflow are verified locally; the feature is not yet merged or deployed. A customer API key and AWS role are needed for a genuine end-to-end test. Uploaded bundles remain sensitive workspace evidence and consume a run when accepted. |
| Recurring monitor | Monitor creation, connection preflight, last attempt/success/failure, quota-blocked states, history, comparable-run summaries, signed drift export, and alerts exist in source. Comparisons are withheld when scope/settings/coverage differ. | The history endpoint computes comparisons from up to 50 stored completed reports. Customer source behavior and scheduled production processing still need a customer-safe workspace check. Alert incidents are per run; durable grouping/suppression and lifecycle context would reduce repeated-notification fatigue. |
| Review and audit | Review cases, assignments, decisions, report-fingerprint checks, and a downloadable JSON review packet exist. | This is an application-level event trail, not tamper-proof against privileged database operators. A pilot should test reviewer handoff, retention, export, and deletion expectations before any regulated-use claims. |
| Paid activation | Three plans and server-enforced quotas are implemented; synthetic signed webhook lifecycle tests exist. The owner has stated live Dodo payments work. | This audit did not create a purchase or replay a Dodo-originated signed event. No live subscription-to-entitlement transition is independently verified here. Avoid a charge without a test-mode path. |
| Email and support | Contact and opt-in monitor alert email code paths exist; alert delivery is idempotent and retryable. | Provider acceptance and inbox delivery were not tested with an owner-approved recipient. Enterprise support remains contact-led; no SLA should be implied. |
| Identity and integrations | The public provider endpoint advertises GitHub OAuth. Workspace API keys support server-enforced scopes, expiry, revocation, and a request counter. | Provider discovery is not proof of authorization/callback or key behavior in a dedicated production test workspace. Keys are workspace integration credentials, not a general public developer API platform with independently validated metering/webhook guarantees. |

## Implemented customer improvement in this branch

The Inspector CLI now offers a customer-owned capture-and-submit command. It:

1. requires a workspace API key from `BERGSCOPE_API_KEY` with only `scans:create` and `scans:read`;
2. captures using the local AWS profile/credential chain (or a configured S3-compatible endpoint);
3. uploads a single metadata-only ZIP and never automatically retries an upload whose acknowledgement is lost;
4. polls the accepted run with bounded backoff and tells the operator to inspect run history before resubmitting after an uncertain timeout;
5. checks the returned report's fingerprint and Ed25519 signature and only then atomically saves the report; and
6. refuses to overwrite an existing file unless `--force` is explicit.

The uploaded metadata bundle can include object names, partition values, and statistics. It is stored with the workspace and remains until an administrator deletes the run. Every accepted submission consumes one monthly run. This is not a write path to the customer's catalog or bucket.

The public Docs, root README, and CLI guide explain the setup, scope, permissions, data handling, CI secret use, and duplicate-submission caveat. See [CLI guide](cli/README.md) and [Docs source](apps/web/app/docs/page.tsx).

Workspace monitor history also has a signed JSON export (`bergscope.monitor-drift.v1`) containing at most 50 completed observations, report fingerprints, comparisons, coverage notes, and explicit interpretation limits. The dashboard exposes this download beside the selected monitor history. This makes the current bounded view portable for review; comparison provenance is still computed from stored reports on request rather than retained as an independent immutable event.

## Prioritized follow-up

### P0 — prove the paid activation and first useful result

1. After this branch is deployed, test `iceberg-ledger submit` and the signed drift export with a dedicated test workspace, a short-lived AWS role, and a low-sensitivity test prefix. Verify the run appears once, quota is charged once, the report and export verify locally, and coverage warnings are visible.
2. Exercise a Dodo test-mode/provider-generated signed event through activation, cancellation, and past-due handling without a live charge. Verify the resulting plan limits in the same dedicated workspace.
3. Exercise GitHub OAuth through the callback without creating a duplicate account; send a contact/alert test only to an owner-approved address.
4. Confirm worker/scheduler processing and monitor history in a dedicated workspace; `/api/health` alone is not enough.

### P1 — make recurring evidence operationally useful

- Add grouped alert incidents with occurrence counts, first/last seen, clear re-open behavior, and delivery only for material changes. Keep every underlying run report and acknowledgement/audit event available; do not hide recurring failures.
- Retain comparison provenance (scope/settings version references) alongside current signed drift exports; improve grouped alert incidents and suppression without hiding any underlying run.
- Add least-privilege policy copy/validation against the actual calls enabled by a customer's configuration, including a clear distinction between the customer's capture identity and any hosted caller identity.

### P2 — build the enterprise 3.0 evidence plane carefully

- Durable cross-run drift review with retained comparison provenance, optional customer-controlled retention, and audit-ready export.
- Stronger tamper-evidence options for review events and export manifests, with explicit key rotation and verification semantics.
- Lifecycle transition context and additional storage/catalog connectors only after provider-specific conformance tests cover version IDs, delete markers, pagination, permissions, and incomplete inventory behavior.

Do not position unverified features or future roadmap work as shipped. Do not add more connectors before proving the current first-scan and paid activation paths with design partners.

## Verification performed for this change

- Full backend suite: **97 passed**.
- Ruff: passed for the full repository after import cleanup.
- Web `npm run typecheck`, `npm run lint`, and optimized `npm run build`: passed.
- CLI submit unit tests cover successful upload/poll/verification, required scoped key, unsafe API URLs, overwrite protection, lost upload acknowledgement without retry, and invalid report signatures.
- Monitor drift packet tests verify the Ed25519 signature, workspace/monitor identity, bounded observations, private no-store headers, and explicit interpretation limits.
- Live read-only sweep: 24/24 sitemap URLs returned 200; all direct public and system routes listed above returned 200. No production customer account, cloud scan, subscription, email, or alert mutation was created.

## Completion boundary

This is a readiness assessment and a shipped-to-branch workflow improvement, not proof that all customer-facing workflows are fully accepted in production. The customer-owned CLI and signed drift export must be merged/deployed, then exercised with a dedicated test workspace. Live Dodo entitlement, email delivery, full OAuth, and customer-source monitor processing remain unverified in this pass.
