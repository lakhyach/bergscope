# Bergscope live product audit

## Current follow-up — 28 December 2026

- **Customer-path availability is blocked by the database provider.** Public `/api/health` returns HTTP 503 (`degraded`); the production API container is running but unhealthy. Fresh API logs show Neon rejecting connections because the account/project quota has been exceeded. Public `/pricing` and `/workspace` HTML return 200 and `/api/auth/providers` reports GitHub enabled, but these do not establish successful sign-in, customer-data access, checkout, webhook processing, or paid entitlement. No database plan, account billing, credentials, or production data were changed.
- **Discovery is mixed by search engine.** A fresh Google exact-brand search for `"Bergscope" Apache Iceberg` shows the official domain first with multiple official pages below. Google Search Console's three-month Generative AI report shows 6 impressions and 0 clicks. Bing's first page for the same query shows LinkedIn and SaaSHub, not bergscope.com. All 28 sitemap URLs returned HTTP 200.
- **Bing URL notification is failing, not completed.** The public root IndexNow key file returns the same text as the local notification script's key. A 28-URL notification to IndexNow and a single-root notification to Bing both return HTTP 403, including when `keyLocation` is explicit. The response asks to verify the site using the key. The available Bing Webmaster tab is signed out, so authenticated property verification and URL-submission status remain unknown.
- **Current implementation evidence:** backend tests for monitor history, monitor status, review cases, and signed review-packet verification passed (**28 passed**). Source code includes comparable monitor snapshots, suppressed comparisons for changed scope/settings/coverage, bounded signed drift exports, assigned review cases, and fingerprint-linked signed packets. These features are 2.0 functionality in code, not unfinished 3.0 promises. This targeted test result does not prove the live database-backed customer path while production health is degraded.
- **Local, not released:** the current working tree includes a retryable workspace-service-unavailable state instead of treating every `auth/me` failure as sign-out, plus a shared public notice when `/api/health` returns an error. Lint, type-check, production build, and targeted Playwright coverage passed for the notice’s degraded and recovered states. Homepage/report copy changes are also described in the customer-readiness audit. These edits are not live. The production deploy health gate must stay closed until Neon accepts connections and `/api/health` returns ready.

**Reviewed:** 15 December 2026 (post-rollout)
**Target:** `https://bergscope.com`
**Scope:** Public customer journey, discovery pages, synthetic analysis, pricing and plan implementation, live health, and publicly observable integration readiness. The approved Bergscope image rollout is recorded below. No account, subscription, message, or customer data was created.

## AWS live-scan identity gap — 15 December 2026

- Code inspection confirms hosted AWS preflight and scan workers call STS `AssumeRole` with ambient credentials from the Bergscope runtime. The customer role ARN and workspace ExternalId do not provide the caller identity needed to make that STS call.
- `compose.hostinger.yml` does not pass `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`, web-identity configuration, or another Bergscope AWS caller identity to the API/worker. The checked local `.env.production` has no `AWS_*` or `BERGSCOPE_AWS_*` variables. This does not reveal whether Hostinger injects a platform identity outside Compose; the live caller identity could not be inspected because VPS SSH authentication is unavailable.
- Added a sanitized, actionable preflight message for AWS `NoCredentialsError` / `PartialCredentialsError`; the worker’s customer-visible scan failure also explains the CLI offline-bundle fallback. Workspace guidance and Docs now explain that the hosted identity must be configured before a customer role can be assumed.
- Added a regression test for the no-credentials preflight path. Local full-stack behavior and the Hostinger runtime identity still require verification. Until the live identity is confirmed, **hosted AWS scans and AWS Glue live capture are unverified and must not be promised as ready**; the documented Inspector CLI/offline-bundle path remains the available customer-owned execution path.
- Follow-up reliability fix: worker-level `NoCredentialsError` and `PartialCredentialsError` now fail immediately instead of entering transient-error retry backoff. This does not resolve the missing hosted identity; it shortens the time to a clear customer-facing error. Regression coverage passes locally.

## Live-source acceptance guard — 15 December 2026

- Live scan submissions and monitor setup now run the same bounded, read-only connection checks server-side before queueing work or saving a monitor. Failed checks return their sanitized name and next step; a failed scan preflight does not consume monthly scan allowance. Warnings remain non-blocking and continue to identify incomplete evidence coverage.
- The workspace API error renderer now displays the preflight checks returned by the server. Documentation describes the automatic acceptance check as well as the optional manual check.
- Added endpoint regression tests for failed live-scan and monitor setup. Local validation: full Python suite passed (80 tests), Ruff passed, and frontend lint/typecheck passed. GitHub Actions Python and full-stack checks passed on PR #4; the full-stack run exercised Compose startup, the local MinIO live scan and monitor, billing/timestamp integration, and Playwright E2E.
- This guard makes the missing production AWS identity fail before a customer is charged or left with a broken monitor; it does **not** configure that identity. AWS live scanning remains unavailable until the runtime caller identity is configured and tested.

## CLI distribution install-path gap — 15 December 2026

- The public CLI guide instructed users to install `iceberg-ledger-inspector` from PyPI, but a direct lookup of `https://pypi.org/pypi/iceberg-ledger-inspector/json` returned HTTP 404. That install command could not work for a new user.
- Updated the CLI guide and product docs to install directly from the public GitHub source and explicitly state that a PyPI release is not available yet. This avoids claiming a package release that has not been published.
- Verified a clean Python 3.11 virtual environment can install the package from the public GitHub `main` using the documented VCS install form, resolve its declared dependencies, and run `python -m iceberg_ledger.cli --demo`; it returned the expected synthetic `Retained / Leaked` report with 96,000,001,042 bytes and zero coverage issues. This validates the source-install path, not a PyPI release.
- Validation of the current local changes: `pytest -q` passed (77 tests), Ruff passed, and frontend typecheck, lint, and production build passed. GitHub `Build and verify` passed for the preceding AWS diagnostic commit; the documentation follow-up is being pushed separately for CI.

## Workspace cockpit refresh — 15 December 2026

- Updated the authenticated workspace dashboard with a data-driven seven-day evidence activity graph, animated graph draw, subtle animated evidence-flow particles, refined glass surfaces, improved status contrast, a manual refresh action, and a 30-second refresh cadence. The graph uses actual workspace run records; the workflow visualization describes the read-only evidence sequence and does not claim a scan is active unless a real queued/running scan exists.
- Frontend `npm run typecheck`, `npm run lint`, and `npm run build` passed locally. GitHub `Build and verify` run 87 passed, including Python and full-stack integration; the production container publish job completed successfully.
- Automatic Hostinger update failed with Cloudflare 1010 (`browser_signature_banned`, non-retryable). Tailscale SSH from this workstation could not authenticate to the VPS, so no manual deployment was performed. Live `/api/health` still reports `ready`, but the refreshed dashboard is **not confirmed live**. Published image revision: `d5a3654a7489f9928cd8a04b8945fe03d7ce117f`.
- The cockpit is not a static mock: its seven-day graph and outcome donut are derived from the authenticated workspace APIs; queued/running state, monitor count, and unacknowledged alerts use loaded run/monitor/alert records. The styling supports the requested premium glass interface and collapses the chart/flow and workspace controls for narrow screens. The latest dashboard design has not been re-verified against a live signed-in workspace in this audit.

### Workspace dashboard follow-up — 15 December 2026

- The activity trend previously counted only the latest 100 run records, which made longer customer histories appear incomplete. Added a workspace-scoped `/scans/activity` endpoint with a maximum 90-day window and zero-filled dates, available to users who already have scan-read access.
- The dashboard now offers 7-, 30-, and 90-day views. Longer windows group dates into readable intervals; chart totals are labeled separately from status cards, which summarize the latest 100 runs. The visual evidence path remains descriptive and does not claim a live scan unless one is queued or running.
- Verification on this branch: API activity endpoint regression tests **3 passed**; Ruff, frontend typecheck, lint, and production build passed. This change is not yet merged or confirmed on the live app.

### Customer data controls and dashboard polish — 15 December 2026

- Fixed the 30/90-day activity graph’s time buckets so every date contributes to exactly one interval; 90-day totals no longer overlap or double-count days.
- Added owner/admin-only deletion for completed and failed evidence runs. The API rejects queued/running runs, blocks API-key use, locks the run row during the state check, removes the uploaded bundle/report and FK-linked review/alert history, and does not restore quota. Public fingerprint receipts remain available and are disclosed before confirmation.
- Added the delete action in workspace run history, a confirmation describing the retained public receipt/download copies and removed workspace history, API documentation, and privacy-notice language. Refined glass-card hover light while preserving reduced-motion behavior.
- Local verification: full backend suite **87 passed**, Ruff passed, frontend typecheck/lint/optimized build passed. Docker Desktop’s Linux engine was unavailable locally, so Compose-backed verification ran in GitHub Actions instead; both Python and full-stack jobs passed, including Compose integrations and Playwright E2E on commit `69e3444`. This branch is not live until merged and deployed.

## Roadmap accuracy refresh — 15 December 2026

- Corrected the public product-page architecture and roadmap copy: monitor history, read-only preflight, governed review, and fingerprint-linked review packets are identified as Bergscope 2.0 capabilities; future cards now describe extensions instead of relabeling shipped functionality as planned for 3.0.
- Verified locally with frontend typecheck, lint, and optimized production build; GitHub Python and full-stack CI both passed.
- Deployed GHCR web and engine images labeled `934983ad57b8d7e7f232c05effb1538b3cafbe94` over the authorized Tailscale route after Hostinger’s deploy action returned its non-retryable Cloudflare 1010 response. Only Bergscope’s Compose project was recreated.
- Production web and engine image labels both identify revision `934983ad57b8d7e7f232c05effb1538b3cafbe94`. `/`, `/product`, `/workspace`, `/docs`, `/pricing`, and `/api/health` returned HTTP 200; the product page contains the corrected 2.0/current and future roadmap copy. All four Bergscope services are running and healthy where a health check is configured; Zancta remains healthy.
- A read-only check inside the live API reports Dodo checkout prerequisites ready for Design Partner, Platform, and Enterprise. The readiness predicate requires the live-mode setting, API and webhook credentials, and the matching product ID; only boolean results were inspected, not the values.

## Alert-email rollout refresh — 15 December 2026

- Merged PR #3 (`b4e829185ea2b607109f2a407689b59e1588eeec`) after its Python and full-stack CI checks passed, including Compose integration, billing/timestamp integrations, and Playwright E2E.
- The Hostinger GitHub Actions deploy step returned Cloudflare 1010 (`browser_signature_banned`, non-retryable). Per its response, I did not retry that endpoint. Using the already-authorized Tailscale route, I pulled the published GHCR images and updated only the `bergscope-production` Compose project; no credentials or Compose configuration were changed.
- After rollout, all four Bergscope services were running and the API was healthy. The API reported that migration `013_alert_email_delivery.sql` is applied. The separately running Zancta production container retained ID `e27305920612` and remained healthy.
- Public `/`, `/workspace`, `/docs`, `/pricing`, `/api/health`, and `/api/auth/providers` returned HTTP 200 after rollout.
- Alert email is an opt-in member feature and remains disabled by default. No email was sent during verification; provider credentials being configured and a successful migration do not demonstrate inbox delivery.

## Current live audit refresh — 15 December 2026

- Fetched the current sitemap and checked every listed URL: **24/24 returned HTTP 200**.
- Live `/api/health` returned `{"status":"ready"}` and `/api/auth/providers` returned `{"github":true}`.
- Ran the read-only public customer journeys against production with Playwright: **4 passed** for the synthetic report/export/signature-verification path, docs and legal navigation, product overview, and pricing-plan selection through signup (without creating an account or starting checkout).
- Pulled and deployed GHCR web and engine images labeled `b4e829185ea2b607109f2a407689b59e1588eeec` over Tailscale SSH. The existing root-owned production Compose file and environment were used without displaying or changing credentials.
- After rollout, the API was healthy and `/`, `/workspace`, `/docs`, `/pricing`, `/api/health`, and `/api/auth/providers` all returned HTTP 200. The four Bergscope services were running; Zancta production retained its pre-rollout container ID and remained healthy.
- This rollout includes the premium workspace dashboard, monitor history, and Dodo customer-portal code. These checks establish deployment and route availability, not live paid activation, a portal session against a test customer, or successful processing of a customer workspace monitor.
- The opt-in monitor-alert email feature is now deployed with migration 013. The code and migration are live, but actual email delivery is unverified because no approved recipient test was sent.

## Live status update — 15 December 2026

The routing outage is **resolved**. The active shared Traefik proxy already existed in the Zancta staging stack and owned ports 80/443. Its logs showed that the Bergscope router rule contained literal backslashes before the backticks (``Host(\`bergscope.com\`)``), which Traefik rejected as an illegal character; requests therefore fell through to Traefik's plain-text 404 handler. I corrected the Bergscope rule in its Hostinger Compose application to ``Host(`bergscope.com`) || Host(`www.bergscope.com`)`` and redeployed only `bergscope-production`. Hostinger reported the deployment complete and all four Bergscope containers running. A read-only sweep returned HTTP 200 for all 24 URLs in the published sitemap, both apex and `www` `/api/health` endpoints returned `{"status":"ready"}`, and the Zancta production and staging homepages continued returning HTTP 200.

I also tried Hostinger's shared Traefik template after the user authorized it. Hostinger created a stopped `traefik-ceto` app, but it could not bind ports 80 and 443 because the existing shared proxy already owns them. I did not alter or remove that stopped app or change Zancta's proxy configuration. Public route checks confirm the existing shared proxy now routes Bergscope correctly.

The user added the existing Dodo webhook secret in Hostinger. An unsigned empty request to `/api/billing/dodo/webhook` returned `400` rather than `503`, consistent with the API reaching payload/signature validation; this is not evidence of valid signature handling or paid entitlement activation. No credential was changed or exposed in this report.

**Routing recovery:** complete and verified for the published sitemap, API health, and the Zancta production/staging homepage checks. A plain unsigned request to the Dodo webhook may still be rejected by payload/signature validation; the route fix does not establish that a valid Dodo-signed event grants subscription entitlements. No signed event, charge, or entitlement mutation was generated as part of this routing repair.

## Executive assessment

Bergscope has a credible, technically differentiated evidence workflow for Apache Iceberg. The public synthetic sandbox works end to end, the report verifier and export formats are available, the pricing tiers match backend limits, and all 24 sitemap pages loaded successfully during this pass. The production deployment reports ready and GitHub sign-in enabled. The product is **not yet ready to claim complete production customer readiness**: a missing/unsigned Dodo webhook request reaching validation is not proof of a valid signature or paid entitlement activation, and the live checks do not establish delivery of customer notifications or successful scans against a customer source.

The deployed revision includes the fail-closed provider checkout guard, bounded read-only connection preflight, monitor history, governed-review workflow, workspace API-key scopes and usage counters, and the dashboard and billing-portal changes. Deployment and public route checks do not establish the full authenticated behavior of each feature; each still needs customer-safe workflow verification.

## Evidence collected

| Area | Result | Evidence and limit |
| --- | --- | --- |
| Public pages | **Pass** | All 24 URLs in the live sitemap returned HTTP 200. A scan of 34 unique internal links found no broken GET targets. |
| Discovery | **Pass** | `robots.txt` and `sitemap.xml` return 200; robots allows public pages and excludes `/api/` and `/workspace/`. |
| Live service health | **Pass, limited** | The public `/api/health` proxy currently returns only `{"status":"ready"}`. The backend health probe checks database, Redis, and worker heartbeat, but the public proxy collapses that detail. This confirms component readiness at probe time; it does not prove a customer monitor completed successfully. |
| Synthetic value path | **Pass** | Isolated browser run of the public sandbox completed in 0.13 s, showed 96 GB eligible bytes, a $2.06/month illustrative estimate, observed coverage, object findings, lineage/deletion tabs, fingerprint, and JSON/HTML/PDF exports. This is synthetic data, not customer savings. |
| Public fixtures and exports | **Pass** | All three named scenario reports and ZIP fixtures returned 200. Public report JSON export returned 200. |
| Pricing and plan limits | **Code + prior verification** | Public plan copy says 10/25/2, 30/100/10, and 150/500/50 (runs/tables/monitors). The backend constants enforce those limits. No live purchase was made, so paid activation is not proven. |
| Dodo checkout and entitlement webhook | **All three live checkout configurations ready; signed lifecycle fixture passes; provider delivery and purchase unverified** | A read-only production check returned `true` for checkout readiness on all three plans without exposing environment values. Full-stack CI sends synthetically signed Standard Webhooks payloads through the Dodo endpoint against an isolated database. It verifies activation, one-time plan application on duplicate delivery, cancellation downgrade, and rejection of a delayed stale activation. This does not verify Dodo's dashboard-generated signature, an actual purchase, or live customer entitlement. |
| GitHub sign-in | **Available** | Live `GET /api/auth/providers` returned `{"github":true}` after deployment. No authorization or account creation was performed. |
| Contact delivery | **Configured; delivery unverified** | The running API container has non-empty `RESEND_API_KEY` and `EMAIL_FROM` values. I checked presence only and did not display values or send a message. Provider acceptance and inbox delivery remain unverified. |
| Browser errors | **Pass for inspected pages** | No browser console errors were reported on the pricing page. No errors appeared during the synthetic scan interaction. |

An earlier 15 December snapshot found `/api/health`, `/api/auth/providers`, `/pricing`, and `/docs` returned HTTP 200, while GitHub auth was disabled and an empty JSON POST to the Dodo webhook returned HTTP 503. The current refresh above supersedes those two configuration observations: GitHub auth now reports enabled, and the unsigned webhook request reached validation. The assumed path `/api/billing/plans` returned 404; it is not a valid endpoint and provides no evidence about billing configuration. The signed Dodo lifecycle test uses only an isolated CI database and synthetic events; no live payment or production entitlement was created.

On 15 December, the user added the existing `DODO_WEBHOOK_SECRET` directly in Hostinger. The environment editor showed the key with a non-empty value; the value was not copied into the repository or final response. The latest approved deployment pulled both GHCR images at revision `c623b226807b88f44f6ffe35c4b7627106a54936` through Tailscale SSH, then recreated only the `bergscope-production` services. The current API health and authentication-provider checks are recorded above. An empty JSON POST to the Dodo webhook previously returned HTTP 400, consistent with reaching request validation; this is not a valid signature or a paid-entitlement test.

`/sandbox` itself returns 404; it is not linked as a standalone route. The actual CTA uses `/#sandbox`, and that section is present and working on the homepage, so this is not counted as a broken customer link.

## Changes made in this pass

- Added `provider_checkout_ready` in `services/iceberg_ledger/billing.py`. In production, Dodo and Paddle must be explicitly in live mode, Stripe must use a live secret key, provider API and webhook secrets must both exist, and the requested tier's product ID must be configured.
- The workspace billing API only advertises a provider when all three plan products pass that readiness check.
- The checkout function repeats the readiness check server-side before making an external checkout request; hiding the UI alone cannot bypass it.
- The workspace now tells buyers checkout is temporarily unavailable and offers a contact route if no provider is ready.
- Added regression coverage for incomplete webhook configuration and production-mode validation.
- Added a member-visible monitor history endpoint and UI. It returns up to 50 completed runs for that monitor within the authorized workspace and shows report fingerprint, verdict, storage estimate, findings, object/version counts, and coverage gaps. This first v3 slice reuses existing signed reports; it does not claim a like-for-like trend when scope or coverage changes. It is in deployed revision `c623b226807b88f44f6ffe35c4b7627106a54936`; authenticated customer behavior still needs a safe test.
- Monitor history now calculates changes from the next older capture only when selected scope, source, selector, scan options, and coverage all match. Otherwise it marks the run not comparable and suppresses deltas. The API does not return the internal fields used for this comparison, and the workspace labels bytes and cost as estimates.
- Added a workspace-admin-only read-only connection preflight. It assumes the configured customer role, checks bucket versioning, performs a one-entry version-list request at the configured prefix, checks up to 20 selected Glue namespaces with at most 10 tables each, and optionally checks headers for a selected metadata object. It returns sanitized outcomes, retains no customer inventory, consumes no scan allowance, and does not bind an unconfirmed Design Partner scope. It is in the deployed source revision; customer-source behavior remains unverified.
- Documented the preflight checks, warning meanings, limits, and scope behavior in the Connect sources chapter. The new monitor history and preflight UI include a narrow mobile layout.
- Added comparable-run deltas to monitor history. Deltas are suppressed when the exact scope, source, selector, scan options, or coverage differ; the API strips comparison-only fields before returning results.
- Added next scheduled attempt, latest run status/time, and last success/failure timestamps to the workspace monitor list. A monitor with no completed scan is now visibly distinguishable from one that has produced evidence.
- Scheduler attempts blocked by an exhausted monthly allowance now create a failed monitor-operation record and a `plan_limit` alert with the retry time. The scheduler does not queue a scan, write a report, emit scan telemetry, or call `charge_run` successfully. The workspace labels this “not run · plan limit” and shows the reason; docs explicitly distinguish it from scan evidence.
- Production readiness code includes a two-minute Redis heartbeat from the scheduled Celery recovery task. `/health` checks database, Redis, and that heartbeat, returns component states, and returns HTTP 503 when the scheduler/worker path has gone stale. Compose dependencies let the worker and scheduler start after the API process starts, avoiding a health-check startup deadlock. The code is in the deployed revision, but the public `/api/health` response is only generic readiness and does not prove scheduled work is processing.
- Scheduled recovery isolates each workspace and each Celery dispatch. A transaction or dispatch failure for one workspace is logged and counted while remaining workspaces continue; queued scans and meter events remain available to the next recovery pass. The heartbeat reports partial recovery, which `/health` exposes as HTTP 200 with `status: degraded` and `worker: partial` so one tenant issue does not restart the whole service. Regression tests cover workspace isolation and partial health. This code is in the deployed revision; live worker processing has not been exercised against a customer workspace.
- Workspace alerts now behave as a triage queue: open alerts sort first, workspace admins can acknowledge them, and the record retains acknowledgement time and actor. The action requires a same-origin workspace-admin session; workspace API keys and regular members cannot acknowledge alerts. The UI shows who acknowledged each item, with a safe fallback if that account is later removed. The code is included in the deployed revision; an authenticated customer workflow still needs verification.
- Added a governed review case for each completed signed report. Workspace admins open and assign cases; an assigned member or admin can approve, reject with a reason, or request more evidence; admins can reopen closed cases. Each event records actor, timestamp, note, assignment, and the verified report fingerprint. Run-row locking serializes case creation and decisions; tenant-scoped tables cascade with the source run. This is an application-level event history, not a tamper-proof audit log against privileged database operators. It does not alter storage or claim compliance. It is in the deployed revision; authenticated customer behavior still needs a safe test.
- Added a private JSON review packet download containing the signed report envelope plus its case and decision history. The endpoint re-verifies the report signature, checks every event’s fingerprint against it, and sends `no-store` cache headers. It does not embed the source metadata bundle; that remains a separate workspace download. It is in the deployed revision; authenticated customer behavior still needs a safe test.
- Improved the hosted-checkout return flow. Stripe and Dodo now return to explicit workspace billing states; the authenticated owner view polls the server-recorded subscription briefly and distinguishes confirmed entitlement from a delayed or missing signed webhook. A checkout redirect alone never grants paid limits. This is in the deployed revision; no live purchase was created to exercise it.
- Added six per-key API permissions: scan read, offline scan create, original bundle download, monitor read, alert read, and review read. Every key-eligible route checks the required permission server-side; admin actions remain session-only. New keys default to scan/report reads; legacy keys retain existing permissions through a migration default. This is in the deployed revision; scope enforcement still needs a dedicated live test workspace.
- Added a durable request counter for API keys. A request is counted only when its key is unexpired, belongs to the requested workspace, and has the route's required scope; the workspace admin view shows the count with expiry and last-use time. This supports basic integration usage audits, but is not a per-route analytics or billing meter. It is in the deployed revision; usage behavior needs a dedicated live test workspace.
- Fixed Next.js 16 navigation with global smooth scrolling by enabling its route-transition scroll override. A local browser regression now scrolls to the end of Docs, selects Home, and verifies the destination returns to the top.

## Highest-priority customer work

### P0 — Close the paid activation path

1. The Dodo live checkout configuration is ready for all three plans, and the webhook secret is configured in Hostinger. Full-stack CI now verifies synthetic signed activation, duplicate-delivery idempotency, cancellation downgrade, and stale-event ordering against an isolated database. These tests prove the handler and entitlement state transitions, not delivery of Dodo-originated signatures or a live purchase.
2. Use Dodo's dashboard testing/replay flow or a Dodo test-mode endpoint to verify a provider-generated signed sample. Then verify subscription activation, cancellation-at-period-end semantics, and past-due access deadlines with a test subscription before claiming the paid activation path is live-verified.
3. Send one contact-form and one monitor-alert test to an owner-approved recipient. Confirm provider acceptance, user-facing status, and support inbox handling without using customer addresses.
4. Verify the full GitHub authorization and callback flow without creating duplicate customer accounts; the live API currently advertises GitHub sign-in as enabled.

The live app is deployed. The application-level Dodo lifecycle and signature checks pass in synthetic CI integration, while paid activation remains unverified until a Dodo-originated test delivery and the resulting entitlement are confirmed.

### P1 — Make recurring operations dependable

- Monitor snapshots, comparable drift history, latest-success/latest-failure/next-run status, and signed bounded drift exports are implemented in the current code. Keep them behind worker/scheduler health and verify operation using a customer-safe pilot; container health or a successful synthetic integration is not enough.
- Monitor-alert email is deployed: each member opts in individually, pending sends are cancelled when they opt out, delivery history is visible to workspace admins, transient failures retry with bounded backoff, and Resend requests use an idempotency key. Customer-owned webhooks, configurable routing, and an owner-approved provider delivery check remain future work.
- Add guided preflight-generated least-privilege policy validation and actionable remediation. Current preflight checks a bounded subset of S3/Glue calls; it does not prove a complete scan can read every required metadata object or version. Missing inventory must remain inconclusive, never appear as proof of absence.
- Verify API-key rotation, scope enforcement, and usage counts in a dedicated test workspace before marketing keys as general integration credentials.

### P2 — Extend 2.0 workflows into a customer-validated 3.0

1. **Lifecycle context:** read and explain the applicable object-store lifecycle rules alongside observed object versions, with permission and rule-coverage gaps called out. Do not predict deletion as fact or treat a configured rule as proof it ran.
2. **Stronger evidence retention:** make report and review-history retention configurable, provide explicit export/expiry controls, and document which fingerprints remain public after workspace deletion. Regulated-use claims require external review and customer validation.
3. **Portable review packet extensions:** the current signed report and review packet already include scope, signature identity, and fingerprint-linked reviewer history. Any future extension should add only customer-approved source evidence and make data minimization, redaction, and retention behavior clear.
4. **Broader storage/catalog support:** add providers only after conformance tests cover version listing, delete markers, pagination, lifecycle semantics, permissions, and incomplete-inventory behavior. The current supported boundary remains Iceberg with S3/Glue and documented S3-compatible/CLI workflows; do not imply Azure, GCS, Hive, or other catalog support.
5. **Cross-scope analysis:** consider fleet-level views only after customers can compare scopes without exposing another workspace’s names, object paths, or reports. Preserve tenant isolation and report scope in every aggregate.

These are candidate directions, not shipped capabilities, committed release contents, or dates. Prioritize them only after database availability, first-customer onboarding, a successful scoped report, monitoring continuity, provider delivery, and a paid activation path are verified with design partners.

## Commercial and onboarding risks

- The synthetic example shows $2.06/month of estimated storage cost against subscriptions priced at $299, $499, and $1,499/month. That is useful as a workflow example, but it does not demonstrate ROI at current plan prices. Sales should qualify large storage scopes and quantify review labor, recovery, and audit-preparation value with customer-provided assumptions before recommending a tier.
- There is no verified live paid conversion in this audit. Analytics events, synthetic scans, page views, and search indexing must not be presented as paying customers or proof of product-market fit.
- First real scan setup asks the customer to understand S3/Glue scope and permissions. A bounded read-only preflight is now implemented locally; the next activation improvements are generated least-privilege policy validation, provider-policy examples, and a real customer pilot to confirm the required read set.
- Enterprise support must remain contact-led until a response-time commitment is staffed, tracked, and explicitly offered.

## Verification run

- `ruff check` on the changed Python API, worker, and regression-test modules: passed after a style fix.
- `pytest -q`: the full backend suite passed **76 tests** after alert-delivery conflict handling was added.
- GitHub full-stack billing integration on revision `06622fb7074851922b37b0bff70e9d3c31bb0cd9`: passed signed Dodo activation, duplicate delivery, cancellation, and stale-event ordering using synthetic payloads in an isolated database. This is not a live Dodo checkout or subscription.
- Frontend `npm run typecheck`: passed.
- Frontend `npm run lint -- --no-warn-ignored`: passed.
- Frontend `npm run build`: passed; Next.js generated all 39 application routes/pages.
- Current refresh: **full backend suite: 70 passed**; Ruff passed across `services/iceberg_ledger` and `tests`; frontend typecheck, lint, and production build passed after adding opt-in alert email; `git diff --check` passed.
- `docker compose --env-file .env.production -f compose.production.yml config --quiet`: passed. This validates local Compose interpolation only; it does not establish that Hostinger has matching values or that the live services have restarted on this revision.
- Local Playwright checks: **4 passed** across Docs/legal navigation (including return-to-top), product overview, pricing-plan selection through signup, and contact form confirmation. Contact delivery was mocked; this does not verify Resend delivery.
- Local Docker Compose integration checks: live MinIO scan and scheduled monitor passed; signed Stripe subscription and invoice application/idempotency plus PDF/RLS passed; RFC 3161 timestamp verification passed.
- Local browser end-to-end suite: **11 passed, 1 skipped**. It covers the synthetic report journey, public pages and legal links, pricing selection, contact confirmation, API-key scope/count/revocation, workspace invites, mobile calculator/docs, and an offline scan. The GA4-specific test skipped because no measurement ID was configured. One stale checkout-copy assertion was updated to match the current UI before the passing rerun.
- Docker Compose services were stopped after verification without deleting the local persistent volumes.
- Live read-only route and sitemap checks: 24/24 sitemap pages returned 200; 34 internal targets had no GET failures.
- Live synthetic sandbox scan: passed in the isolated browser. No consent choice was saved, no account was created, no email was sent, and no live charge or billing event was generated.

## Current completion status

**Public product and synthetic proof path:** operational in the inspected production journey; 24/24 sitemap URLs returned 200 and four public Playwright journeys passed.
**Backend plan-limit implementation:** present and regression-tested.
**Live readiness:** `/api/health` reports ready and `/api/auth/providers` reports GitHub enabled. These endpoints do not prove payment activation, customer alert delivery, or a successful scheduled scan against a customer source.
**Customer alert email:** deployed with per-member opt-in (off by default), retryable outbox, idempotency protection, cancellation on opt-out, admin delivery history, and privacy-limited message content. Migration 013 is present in production. The full backend suite, Ruff, frontend typecheck/lint/build, and required GitHub CI passed. No real alert email was sent; delivery and contact-form delivery remain unverified.
**Paid purchase → valid signed event → entitlement:** not verified in this read-only audit.
**Workspace operations and governance features:** dashboard redesign, monitor history, connection preflight, quota-blocked monitor events, workspace-isolated recovery, alert acknowledgement, fingerprint-linked review workflow, signed review packet, checkout-return clarity, API-key scopes/request counts, opt-in monitor alert email, and corrected 2.0/roadmap product copy are included in deployed revision `934983ad57b8d7e7f232c05effb1538b3cafbe94`. Review history is application-level and is not tamper-proof against privileged database changes. Authenticated acceptance behavior still requires a dedicated customer-safe test workspace.
**Remaining v3 drift and stronger evidence-retention/tamper-evidence capabilities:** **roadmap only**, with concrete product definitions above.
