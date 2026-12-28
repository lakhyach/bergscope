# Bergscope customer-readiness and product audit

## Practice-to-customer activation fix in progress, 24 December 2026

- The free synthetic sample upload previously consumed a paid monthly run and passed its `ledger-demo/warehouse/events` scope into Design Partner prefix binding. For a Design Partner workspace, that could both reduce paid capacity and bind the workspace to the demo prefix, blocking the customer’s intended source.
- Updated submission and retry handling so only byte-for-byte matches of Bergscope’s server-generated sample bundles are non-billable and skip customer prefix binding. Any modified bundle remains billable, even if its editable manifest says it is synthetic. The UI, pricing footnote, and docs now explain this rule.
- Validation: full Python suite **272 passed**; web lint, TypeScript check, and production build passed. The official sample upload is covered through the bundle upload path, the modified-bundle case remains billable, and failed-run retries preserve the exemption. Commit `dbe29ae` passed Python and full-stack CI, then the container publish/deploy jobs passed. Live pricing and documentation pages show the updated rule; `/api/health` is `ready` and GitHub auth remains advertised. The signed-in customer session was not exercised. The later deletion-copy clarification passed web lint and type-check and is in the next deployment.

## Search visibility and directory privacy follow-up, 24 December 2026

- Google’s live `site:bergscope.com` query now returns the homepage and multiple public pages, including the product page, documentation, calculator, contact, blog, trust, and about pages. This confirms discovery and indexing of public URLs; it does not establish rankings for non-brand queries or placement in AI Overviews.
- A fresh live pass fetched all 28 URLs in the current sitemap: **28/28 returned HTTP 200**. `/api/health` returned `{"status":"ready"}` and `/api/auth/providers` returned `{"github":true}`. These checks establish route/service availability and the advertised GitHub provider, not successful customer scans, OAuth completion, payment activation, or inbox delivery.
- Bing’s `site:bergscope.com` query still returned no results in the live check. Bing Webmaster Tools accepted the sitemap and 28 public URL submissions; its sitemap row showed 28 discovered URLs and status `Processing` with no reported errors or warnings. Submission is not proof of indexing.
- Search Console’s 404 issue report still showed 14 historical affected URLs, last updated 21 December, with validation started 23 December. A current HTTP check of seven examples (`/reviews`, `/alerts`, `/monitors`, `/scans`, `/scans/`, `/scans/bundle`, `/calculator`) returned 200; the legacy workspace paths redirect to workspace pages, while `/calculator` is public. The report is therefore stale relative to this check, but validation completion remains unverified.
- Bing AI Mode currently cited only SaaSHub for its Bergscope facts and repeated the founder name and Dibrugarh location from the directory listing. The authenticated SaaSHub details page was updated to clear founder and startup location fields and to clarify that hosted AWS capture depends on runtime identity configuration. The refreshed public listing no longer shows the name or location and now describes the deployment dependency. Bing AI Mode may retain cached information; recheck it after the directory is recrawled.
- Current search priority: strengthen independent, relevant technical references and customer-confirmed examples, keep public capability claims aligned with runtime limits, and monitor Search Console/Bing Webmaster reports. Search results provide no basis for promising a ranking, AI citation, or viral reach.
- A fresh configuration review found no AWS access-key, session, profile, role, or web-identity variables in the local production environment, and `compose.hostinger.yml` does not forward an AWS caller identity to the engine containers. A VPS-level identity may exist outside this Compose configuration, so this does not prove the live runtime has none. Hosted AWS capture remains unverified; a low-sensitivity customer-approved preflight/capture is needed before claiming it works. The customer-run CLI/offline-bundle route remains the documented fallback.
- The Settings route was present, but its account panel offered workspace switching, invitations, and sign-out without a workspace profile control. Added an owner-only workspace rename endpoint and form with server-side role enforcement and name validation. Local lint, type-check, all 270 backend tests, production build, and GitHub full-stack CI passed. Release `e340750` is deployed; a live unauthenticated profile update returned 401 as expected. The signed-in owner UI was not independently exercised in a customer session.
- The live sitemap’s 28 public routes returned HTTP 200 before this release. The rendered heading text exposed missing spaces across `<br>` boundaries on About, Calculator, and Trust; source spacing was fixed and the deployed About heading now renders as “Storage accountability for Apache Iceberg.”

## Follow-up review, 23 December 2026

- At the time of this earlier check, the signed-in production workspace showed a completed **practice** run, not customer data. Its observed-storage, recoverable-storage, table, and report metrics were blank because no customer scan had been completed in that workspace. The practice run had consumed allowance and its `ledger-demo` scope could also bind a Design Partner workspace; the 24 December activation fix above corrects both issues pending release verification.
- Found one dashboard reporting inconsistency: synthetic practice was included in the workspace's retained/completed run totals even though the storage summary and activation analytics exclude it. Updated the dashboard summary API to report customer runs and synthetic practice separately, and added a visible practice-count note. Practice still counts toward the allowance under the published product rule; changing that rule requires a separately designed anti-abuse entitlement.
- Google Search for the standalone brand currently autocorrects “bergscope” to “periscope.” The signed-in search page offered “Search instead for bergscope”; browser automation was then blocked by an extension overlay, so an exact-query result and AI Mode answer were not verified. Do not infer rankings from Search Console verification, sitemap inclusion, or IndexNow acceptance.
- Validation: full Python suite **267 passed**; frontend lint, TypeScript check, and production build passed. Local Playwright could not connect to `localhost:3000`; Docker Desktop's Linux engine is unavailable on this workstation, so the Compose-backed end-to-end suite remains unverified here. A production deployment and authenticated customer scan have not yet been verified for this follow-up.

## Follow-up review, 17 December 2026

- All 24 current sitemap URLs returned HTTP 200 and the health endpoint returned
  `ready`. Browser inspection confirmed the documentation and pricing titles,
  documentation navigation and no desktop horizontal overflow on the docs page.
- Added read-only lifecycle schedule thresholds to connection preflight. These
  are configured actions and do not establish which objects are eligible or
  whether AWS has processed them.
- Added coverage-gap, missing-path and candidate-storage details to incident
  review so operators can navigate to the source run with more context.
- The Python suite passed (170 tests), and web lint and type checks passed.
  The latest production publish workflow completed successfully, including its
  public health checks. Earlier publish attempts were rejected as superseded.
- Remaining evidence requires a customer-approved cloud capture, scheduled
  monitoring over time, actual provider webhook and email delivery validation,
  and a real user’s review of the results. Public route status and automated
  tests do not establish customer ROI or successful paid activation.

**Reviewed:** 15 December 2026
**Production:** `https://bergscope.com`
**Live release:** `80ed385`
**Deployment:** Published and verified on 15 December 2026.

## What the product solves

Platform/data teams operating Apache Iceberg on versioned S3-compatible storage need to explain where retained bytes came from, whether old versions remain reachable, and what a bounded deletion check actually observed. Today they often combine catalog metadata, object listings, lifecycle settings, and manual review across separate tools. Bergscope’s differentiated paid outcome is a scoped, replayable evidence packet that supports a storage review without modifying customer tables or deleting objects.

The best initial customer is a data-platform or FinOps team with production Iceberg tables, material object-version/storage spend, and an upcoming retention, cleanup, privacy, or audit review. A tiny synthetic example is not enough to justify a $299+ plan; qualify a real scope and compare review time and candidate storage against the package price before making an ROI claim.

## Current production evidence

- All **24 public sitemap URLs** returned HTTP 200 in this pass. The workspace and signup entry pages, robots, and sitemap also returned 200 on the local production build.
- Live `/api/health` returned `{"status":"ready"}` and `/api/auth/providers` returned `{"github":true}`. Neither response proves an end-to-end customer workflow.
- The public pages use Inspector 2.0 and docs 2.0 current. Published tier limits match backend constants: Design Partner 10 runs / 25 tables / 2 monitors; Platform 30 / 100 / 10; Enterprise 150 / 500 / 50.
- The owner confirms Dodo live checkout works. No live charge, subscription change, valid provider-generated production webhook, or purchase-to-entitlement transition was executed in this review.
- No real customer bucket or catalog was scanned. Hosted AWS role assumptions, a customer-run CLI scan, successful scheduled monitoring, Resend inbox delivery, full GitHub callback, and real-customer ROI remain unverified.
- Public HTML checks found no checked operator identity/contact values, common production secret variable names, local development host, TODO/FIXME markers, or “internal only” phrase.

## Customer workflow assessment

| Workflow | Current capability and confidence | Next proof needed |
| --- | --- | --- |
| Discover and evaluate | Public synthetic sandbox, calculator, docs, guides, sample reports, verifier, pricing, and sitemap are live. | Track qualified visits through workspace creation and a first complete report; convert based on customer value, not page traffic alone. |
| Capture and inspect | Web workspace accepts metadata bundles; Inspector CLI supports customer-owned AWS capture, scoped upload, bounded polling, and local signature verification. | Run a customer-approved, low-sensitivity pilot and reconcile expected catalog/object coverage against the report. |
| Scheduled monitoring | Read-only preflight, monitor quotas, scan states, comparable history, signed drift export, and opt-in alert email are implemented. | Confirm a real schedule completes on time, failure states are understandable, emails arrive, and plan quota accounting matches operator expectations. |
| Alert handoff | Durable incidents group repeat observations, track counts/timestamps, retain run links, and resolve only after a later complete successful observation. | Validate real customer schedules and operator handoff; confirm recurrence notifications and false-positive rates with pilot users. |
| Review and audit | Fingerprint-linked review cases, assignments, decision events, and signed workpaper exports exist. | Validate team handoff, report retention/deletion, export interpretation, and operator access boundaries with a real pilot. |
| Paid activation | Three published plans and server-enforced quotas exist; synthetic signed-webhook lifecycle tests pass. | Verify a provider-generated test event in a test environment and inspect the resulting plan limits. No production charge is necessary for this check. |
| Identity and integrations | Workspace API keys support limited scopes, expiry, revocation, and use counts; GitHub is advertised by the public provider endpoint. | Test auth callback and key-based CI submission in a dedicated test workspace without using a customer’s data or generating duplicate accounts. |
| Feedback and renewal | Contact, docs, and support email are public. | Ask for specific feedback after first useful evidence, quantify time-to-value and repeat-monitor use, and request public reviews only from real users without scripted sentiment or fabricated proof. |

## V3 customer-value work delivered in release `80ed385`

Repeated monitor emails and per-run alert rows made handoff noisy. Release `80ed385` adds an incident lifecycle:

1. Consecutive observations for the same workspace, monitor, and category update one active incident and preserve each run as an event.
2. Only the first event in an open incident queues opted-in email. Repeated events update last-seen and occurrence count without repeating the same notification.
3. A failed or coverage-incomplete scan cannot clear evidence. A later complete successful run resolves conditions no longer present; a later recurrence opens a fresh incident and can notify again.
4. Admin acknowledgement is session-only. Members and `alerts:read` API keys can read incidents within workspace RLS boundaries, but API keys cannot acknowledge or administer them.
5. The dashboard now presents grouped incidents while keeping per-run alert history accessible. Docs and customer-facing product copy describe the same behavior.

This improves on-call signal and cross-run review. It does not automatically remediate storage, prove complete bucket inventory, or turn the app event log into an immutable external audit service.

## Verification performed

- **Python:** 102 tests pass, including the new incident grouping, duplicate-event, acknowledgement, workspace-scoping, and coverage-gap cases.
- **Static checks:** Ruff passes for changed Python modules/tests; ESLint, TypeScript, and Next production build pass.
- **Local browser:** home and docs render; at 390 px no horizontal overflow was observed; reduced-motion emulation yields 0.01 ms animation/transition duration and `scroll-behavior: auto`; no current-page console error was observed.
- **Database migration:** GitHub's Docker-backed CI started the complete Compose stack and ran integration checks successfully. Production reports `015_alert_incidents.sql` applied and both incident tables present.

## Roadmap to customer fit

### P0 — prove a repeatable paid outcome

- Complete the migration check and deploy the incident work; verify API readiness and public routes afterward.
- In a dedicated, low-sensitivity pilot, complete one customer-run or hosted capture; compare the exact scope, permissions, coverage gaps, candidate objects, and signed output with the customer’s own source-side checks.
- Validate subscription tier entitlements with a provider-generated test event and ensure the customer can find cancellation/refund instructions.
- Record funnel events for workspace created, first accepted run, first complete report, monitor enabled, first review completed, upgrade, cancellation, and support request. Keep analytics consent and do not synthesize purchase/lead events.

### P1 — deepen the V3 evidence workflow

- Add customer-configured lifecycle-rule context and a conservative preview of affected object versions only after collecting actual rule samples and conformance tests. Clearly label this as a projection, not a promise of what an asynchronous provider lifecycle job has completed.
- Preserve comparison provenance and customer-controlled retention for incident/review packets; define deletion, key rotation, and verification behavior before making stronger audit claims.
- Add connector coverage only with provider-specific tests for version identifiers, delete markers, pagination, permissions, incomplete inventories, and endpoint compatibility.
- Improve first-run guidance around IAM policies, S3 versioning, supported catalog types, size/limits, and expected analysis duration.

### P2 — measure growth honestly

- Focus content and outreach on Iceberg platform owners, data reliability, FinOps, privacy, and security reviewers with a specific cleanup/retention workflow.
- Track qualified conversion, time-to-first-complete-report, monitoring retention, incident acknowledgement time, paid conversion, paid retention, support burden, and customer-confirmed savings/review time.
- Request a review only after a real user reports a successful outcome; never buy, fabricate, or coordinate fake upvotes, ratings, or comments.

## Risks and limits

- Bergscope is evidence and review software, not deletion or recovery automation. Point-in-time results cannot prove total erasure outside the observed permissions and capture window.
- The public synthetic `$2.06` example is not evidence that a buyer will recover more than a subscription price.
- A ready health endpoint does not mean every worker schedule, provider email, real cloud identity, or paid plan event worked.
- This feature is live in release `80ed385`; production health, migration state, container health, and public routes were checked after deployment. Real customer schedule and notification behavior still need pilot evidence.

## Current follow-up, 28 December 2026

- The public `https://bergscope.com/api/health` endpoint now returns HTTP 503 with `{"status":"degraded"}`. This contradicts the earlier ready check above; authenticated production workflows and current account data cannot be verified while the API is degraded. A fresh VPS log check showed IPv4 database connections rejected with the provider’s account/project quota message, while IPv6 attempts failed with network unreachable. This makes the quota rejection the binding failure, not an IPv6-only routing issue. No database plan, billing, credentials, or data were changed in this follow-up.
- The workspace bootstrap treated every failed `auth/me` request as a signed-out session. A server or network failure could therefore send a returning customer to the login screen, even when the session had not been rejected. The client now treats only HTTP 401 as signed out and shows a centered, retryable service-unavailable state for other failures. Generic API errors also distinguish service failures from input errors.
- Local verification after this change: ESLint passed, TypeScript passed, and the Next.js production build generated all 43 routes. A targeted Playwright test against the local production build also passed: a mocked 503 shows the retry state, then a mocked 401 returns to sign-in. These checks do not verify production behavior while the API is degraded.
- The client change is local and not deployed. Deploy only after the live API health gate returns HTTP 200; then verify an anonymous 401 still reaches sign-in and a controlled API 5xx/network failure shows the retry screen without changing session state.
- The open Search Console tab was on the ZANCTA property, so it provided no evidence about Bergscope ownership verification, sitemap processing, or URL inspection. Bing’s open tab was the public Webmaster Tools landing page; its authenticated property status was not available in this check.
- A subsequent live Search Console check selected the verified `sc-domain:bergscope.com` property. Its sitemap report shows success and 28 discovered URLs. A direct Google search for `"Bergscope" Apache Iceberg` currently places bergscope.com first and returns several Bergscope pages beneath it. The Generative AI report shows 6 impressions and 0 clicks in the three-month view; this is limited early exposure, not measurable AI-driven acquisition. Bing’s same exact query showed third-party Bergscope listings but not the official domain in the visible first page. This difference warrants Bing Webmaster ownership/indexing verification and continued observation; it does not justify changing the intentional `robots.txt` exclusions for `/workspace/` and `/api/`.
- Fresh anonymous production checks return 503 for `/api/health`, 200 for `/api/auth/providers` (`github: true`), 401 for `/api/auth/me` (expected while anonymous), and 200 for `/pricing` and `/workspace` HTML. Provider discovery and page delivery are not evidence that OAuth completion, workspace data access, checkout creation, webhook processing, or entitlement changes work. The DB quota failure remains the blocker for authenticated and paid-customer verification.
- A shared public outage notice was added locally to the site layout. It appears when `/api/health` returns a failing status and clears after a healthy response; targeted Playwright coverage passed for both states. This is not deployed while the API health gate remains 503.
- A follow-up review found that the lifecycle completeness predicate was used for telemetry but the monitor incident resolver still checked only the older coverage flags. The resolver now treats unavailable, malformed, incomplete, or unstable live lifecycle context as a coverage incident and does not resolve existing incidents or replace the last comparable policy baseline. Focused monitor/recovery tests pass (20), the full backend suite passes (278), and Ruff passes. This correction is local to the open branch and is not deployed; the production database quota failure remains unresolved.
- Remaining customer proof: successful live sign-in/OAuth, first real customer-run report, scheduled-monitor completion and notification delivery, and plan entitlement after a provider-generated test webhook. Search visibility is not evidence of these workflows.

## Follow-up verification, 28 December 2026

- Fixed a live-capture failure for buckets without lifecycle configuration: an unknown schedule count is no longer compared with a number. Added a regression test and granted the MinIO integration fixture the same lifecycle and Object Lock read actions already present in the generated customer policy. GitHub Actions passed the Python suite, web lint/typecheck/build, Docker MinIO live scan and billing integration, password-reset/timestamp checks, and Playwright suite on branch commit `bb1a3ce`.
- Added a dashboard regression proving that a workspace containing only a synthetic practice report does not show its sample storage, recoverable bytes, or cost as customer evidence. The latest customer report remains the source for these overview metrics; practice usage is explicitly labeled separately.
- Fresh public crawlability check: sitemap returned 28 URLs and all 28 returned HTTP 200. Every page had a unique title and a description and canonical link; `robots.txt` returned 200 and points to the sitemap while disallowing `/api/` and `/workspace/`.
- Production `/api/health` remains HTTP 503. Neon Console currently shows the project on Free at 110.66 compute hours against its 100-hour per-project allowance. Adding billing information did not move the project off Free. No plan or payment change was made. Authenticated customer and paid entitlement workflows remain unverified; PR #7 is open and these changes are not deployed.
- The open Search Console tab timed out during this follow-up, so the property, sitemap-processing, and URL-inspection state was not freshly verified here. The previously recorded Search Console figures above remain the latest evidence available in this audit.

## Latest search visibility and release gate, 28 December 2026

- Rechecked the verified `sc-domain:bergscope.com` property in the owner's Google Search Console session. The sitemap `https://bergscope.com/sitemap.xml` is `Success`, last read Dec 26, with 28 discovered pages. The Page indexing report (last update Dec 25) shows 28 indexed URLs and 57 not indexed across seven reasons: robots exclusions (16), canonical alternates (10), redirects (4), `noindex` (2), crawled but not indexed (10), discovered but not indexed (1), and 404s (14). These are all-known-URL counts, not a list of 57 sitemap URLs; the 28 submitted URLs are the current public sitemap routes.
- The 404 drilldown examples included legacy workspace paths `/reviews`, `/alerts`, `/monitors`, `/scans`, and `/scans/bundle`, plus `www` variants of public/legacy paths. Their last crawl dates were Dec 14–20. Fresh GETs to the shown examples now return HTTP 200 after current redirects: legacy workspace paths route to `/workspace` fragments, and `www.bergscope.com` routes to `bergscope.com`. Google Search Console already shows 404 validation started Dec 23. No additional redirect change is indicated until Google refreshes that report; the `/workspace/` robots exclusion is intentional.
- A direct Google search for `"Bergscope" Iceberg` showed the official Bergscope homepage as the first visible web result and an AI Overview that described the product's read-only Iceberg storage evidence purpose. This is evidence for that query/session, not guaranteed ranking for other queries or users.
- A direct Bing search for the same query showed LinkedIn and SaaSHub Bergscope listings before the official site in the visible web results. Bing AI recognized Bergscope and summarized the product, but its visible citations were LinkedIn and SaaSHub rather than the official domain. This suggests stronger third-party entity citations and continued Bing indexing work; it is not evidence that Bing has indexed the official site for all relevant searches.
- The production health endpoint was checked again and remains HTTP 503 (`degraded`). The sitemap and robots endpoints remain HTTP 200; `robots.txt` allows public paths and disallows only `/api/` and `/workspace/`. These checks do not establish authenticated or paid workflow availability.
- GitHub Actions for PR #7 at `f63ea00270bc4d03676a6e353cda194a6e5bdc5e` completed successfully: Python and full-stack jobs passed, including lint/typecheck/build, Docker Compose integration, live MinIO scan and billing, password-reset/timestamp integration, and Playwright. The PR remains open. Do not merge/deploy it until the production health gate is healthy; current Neon Free compute usage has exceeded the project's included monthly allowance.
- Fresh URL Inspection for `https://bergscope.com/pricing` showed `Discovered - currently not indexed`, with no Google crawl yet. The live test passed and reported the URL available to Google; Search Console accepted a request and confirmed it entered the priority crawl queue. This is a crawl request, not an indexing guarantee. The page is already present in the successful sitemap.
- GitHub Actions for docs-only commit `7bf67bad062e885feb9342801b996c742d136cc7` completed successfully: Python and full-stack jobs passed, including lint/typecheck/build, Docker Compose integration, live MinIO scan and billing, password-reset/timestamp integration, and Playwright. GitHub emitted Node.js 20 deprecation warnings for the current action versions; these did not fail the run.
- A data-truth review found that dashboard customer failure totals included failed official synthetic practice uploads, even though retained and successful totals excluded practice. The summary query now excludes synthetic failures from the customer failure count and exposes them as `practice_failed`; an E2E regression includes a failed practice run and verifies it does not appear in the customer failure total. Local verification: full Python suite **279 passed**, Ruff passed, web lint and TypeScript passed, and the focused Playwright case passed against a local Next server. Docker-backed integration is pending GitHub CI because Docker Desktop is unavailable on this workstation. This patch is not deployed; production health remains 503.

## Database compute and liveness follow-up, 28 December 2026

- Production still returns HTTP 503 from `/api/health`. Source review found that both Hostinger Compose files used this database-backed readiness route as a container healthcheck every 20 seconds. Each check executes PostgreSQL `SELECT 1`; repeated checks can keep a serverless database compute awake and consume its monthly allowance. This is a plausible app-side contributor to the Neon quota exhaustion, not provider-side proof of the exact usage attribution.
- The public status banner also called `/api/health` every 60 seconds even while the service was healthy. It now checks on page load and when the tab becomes visible/focused, and retries once per minute only while degraded. Network failures show the outage notice. This removes the healthy-state polling loop from open public tabs.
- Added a database-free `/live` process endpoint and switched both production Compose healthchecks to it. The public web service now waits for the API process to start rather than for database-backed readiness, so public pages can start and explain an outage while customer API actions remain unavailable. `/health` remains the dependency readiness endpoint and continues to report actual DB/Redis/worker status.
- Local verification after the changes: full Python suite **280 passed**, Ruff passed, web lint and TypeScript passed, the updated targeted Playwright outage-notice/focus/recovery regression passed, and `docker compose config --quiet` passed for both production Compose files using placeholder-only validation variables. Docker-backed runtime integration remains unavailable because the local Docker Desktop Linux engine is not running; CI should run the integration suite before merge. No production deployment or database plan change was made; `/api/health` remains 503, so effect on Neon compute usage and authenticated customer workflows is not yet verified.
