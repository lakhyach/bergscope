# Bergscope live product audit

**Reviewed:** 15 December 2026
**Target:** `https://bergscope.com`
**Scope:** Public discovery and sales pages, live route health, customer-facing workflow, plans and billing code, support readiness, and roadmap fit. No account, payment, customer message, or production data was created or changed during this review.

## Current live status

| Area | Observation | What it proves / does not prove |
| --- | --- | --- |
| Public routes | All 24 sitemap URLs returned HTTP 200. The 35 unique internal targets discovered across the pages also returned 200. | The published pages are reachable; this is not a guarantee of every interaction or every possible URL. |
| Search discovery | `robots.txt` and `sitemap.xml` returned 200. | Crawler entry points are available; indexing and rankings remain search-engine decisions. |
| API health | `/api/health` returned `{"status":"ready"}`. | The route reports ready. It does not expose worker heartbeat or prove scheduled work is being processed. |
| Authentication | `/api/auth/providers` returned `{"github":true}`. | GitHub OAuth is currently advertised by the live API. No sign-in was performed in this audit. |
| Pricing | Design Partner, Platform, and Enterprise appear with limits of 10/25/2, 30/100/10, and 150/500/50 evidence runs / tables per capture / monitors per month. | Public copy matches backend limit constants. No live purchase, refund, or subscription activation was tested. |
| Dodo payments | Existing Dodo webhook configuration was present after the user’s Hostinger update. An unsigned empty webhook request was rejected with HTTP 400. | The endpoint is reachable and validates requests; this is not evidence that a valid provider signature or paid entitlement lifecycle works end to end. |
| Contact delivery | Contact route and public support address are present. | No message was submitted; delivery acceptance and inbox handling remain unverified. |
| Public proof path | The synthetic sandbox, report verifier, and exports are publicly reachable. | Synthetic output is not a customer result or a verified savings claim. |

No live checkout, transaction, signed webhook, or paid entitlement was generated. Dodo support for cancellation and payment-method self-service was also missing from the current app flow before this branch’s change.

## Product assessment

Bergscope focuses on an expensive and concrete Iceberg operations problem: reconciling catalog metadata with object storage to identify candidate orphaned or retained bytes and provide reviewable evidence. The read-only posture, explicit coverage gaps, signed report verification, and synthetic public example are useful foundations for cautious infrastructure teams.

The main adoption constraint is proving a reliable first customer outcome. A buyer needs to understand which storage/catalog combinations are supported, grant a narrow read-only permission set, complete a first scan, interpret inconclusive coverage correctly, and know what their plan includes. The current example demonstrates the mechanics but does not establish customer ROI or real production-source compatibility by itself. Sales should qualify storage scale and audit/recovery labor rather than implying a small sample estimate justifies the subscription price.

## Changes on the current local branch

These changes are in `codex/premium-workspace-dashboard`; they are **not live** and have not been deployed as part of this audit.

- The workspace dashboard was redesigned in the branch’s preceding commit to present operational activity in a more polished, premium layout.
- Monitor history now compares object-level finding changes only when scope, source, scan options, selection, and complete coverage match. It reports newly flagged, no-longer-flagged, and changed observations, while explicitly avoiding the claim that “no longer flagged” means deleted or recovered. Detail loading is capped at 5,000 findings per snapshot and fails closed when details are too large or unavailable.
- Workspace owners with Dodo subscriptions can request a Dodo customer-portal session. The server derives the customer ID from the authorized workspace billing record; the browser cannot supply an arbitrary Dodo customer ID. Returned links are required to use HTTPS on a Dodo Payments domain.

## Priority customer work

### P0 — Prove paid activation and support

1. Exercise Dodo checkout in a supported test mode, process a provider-signed subscription event, and confirm the plan/limits are granted exactly once. Verify cancellation and past-due behavior. Do not use a production customer or charge as a test.
2. Validate the new Dodo portal path against a test customer and confirm that the owner can reach subscription management. Stripe’s existing portal remains available. Paddle and Lemon Squeezy do not have an in-app portal flow yet.
3. Confirm contact-message delivery with an approved test recipient, including failure feedback and a monitored support inbox.
4. Record the supported production matrix in docs: catalog source, object store, permission scope, required inventory/version APIs, known limits, and expected scan duration. Keep unsupported sources clearly labeled.

### P1 — Make recurring operations dependable

- Add external monitor alert destinations with owner configuration, retry/backoff, delivery history, pause/resume, and secret-safe webhook management. Workspace-local alerts alone can be missed.
- Show monitor last success/failure, next run, queue delay, and worker state from real telemetry. The compact public health endpoint cannot establish those details.
- Make source preflight explain each required permission and distinguish permission failure from source absence. Incomplete listings must remain inconclusive and must never become a deletion claim.
- Establish key rotation/revocation guidance and production migration observability for public API keys.
- Collect design-partner evidence on time-to-first-result, false-positive handling, repeat use, and buyer ROI before scaling plan claims.

### P2 — Build v3 around validated workflows

1. **Comparable drift operations:** durable normalized snapshots, time-series views, customer-exportable diffs, and coverage-aware explanations.
2. **Governed review:** reviewer assignment, decisions, comments, retention policy, and append-only/tamper-evident history tied to report fingerprints. Current review history is not immutable against privileged database access.
3. **Portable evidence packets:** scope, capture metadata, coverage limitations, signatures/key identity, reviewer decisions, and offline verification instructions.
4. **Lifecycle and additional connectors:** show pending storage transitions and add providers only after connector conformance tests prove version-listing semantics.

Keep v3 roadmap cards clearly marked as planned until the full workflow ships. Do not imply broad catalog/cloud support or automated remediation before it is implemented and tested. Remediation should remain explicitly customer-controlled.

## Verification for this audit and local change set

- Live read-only sweep: 24/24 sitemap pages and 35/35 discovered internal targets returned HTTP 200.
- Live `/api/health`: HTTP 200, `{"status":"ready"}`.
- Live `/api/auth/providers`: HTTP 200, GitHub enabled.
- Full backend suite after current code changes: **69 passed**.
- Ruff on changed Python API, billing, and test files: passed.
- Frontend TypeScript check: passed after a monitor finding-union type fix.
- Frontend lint: passed.
- Frontend optimized production build: passed; 39 application routes generated.
- Browser suite: 6 passed, 5 API-backed journeys failed, 1 skipped. The failures were caused by this preview running without the API/database services (signup returned 503 and sandbox reports did not load); public pages, docs mobile navigation, pricing, product, and contact UI checks passed. This is not counted as a live-site failure, but it leaves the authenticated dashboard and full API-backed browser flows unverified locally.
- GitHub PR #2 Compose-backed full-stack workflow: passed, including Docker Compose startup, live/billing/timestamp integration checks, and the Playwright suite with its backend services available. GitHub Python workflow also passed. This supersedes the local preview limitation for broad integration coverage; the new authenticated dashboard still has no dedicated visual screenshot test.
- `git diff --check`: passed.
- Visual browser validation of the new authenticated dashboard and a Dodo portal session against a test customer remain before calling these features release-ready.

## Completion status

The observed public routes and discovery surface are healthy. Backend subscription-limit code matches the published tier values, but a real paid customer lifecycle remains unverified. At the time of this audit the live site had not yet received this branch’s dashboard, monitor-drift, or Dodo portal changes; after release, recheck the dashboard route, portal availability for a test subscription, monitor history, and public sitemap. No claim of customer adoption, paid revenue, or product-market fit is supported by this audit.
