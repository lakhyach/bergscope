# Bergscope public-content audit

**Reviewed:** 15 December 2026
**Live target:** [bergscope.com](https://bergscope.com)
**Scope:** every human-facing route in the live XML sitemap, plus the workspace entry pages, robots/sitemap endpoints, and public service health/provider-discovery responses. This is a product-content and exposure check, not legal advice or a live customer acceptance test.

## Live sweep

- All **24 sitemap URLs** returned HTTP 200. The sitemap includes the home, about, product, pricing, contact, blog index and three articles, events, docs, calculator, verifier, trust, two technical guides, four policy pages plus grievance, and three synthetic reports.
- `/workspace`, `/workspace/signup`, `/robots.txt`, and `/sitemap.xml` also returned HTTP 200 on the locally built production app. `/workspace/` remains disallowed to crawlers as intended; it is a sign-in/account-entry route, not a public marketing page.
- Live `/api/health` returned `{"status":"ready"}` and `/api/auth/providers` returned `{"github":true}`. These are service/configuration signals, not proof of a full OAuth login, real source scan, or paid entitlement transition.
- A rendered-HTML scan across the 24 live sitemap pages found none of the checked private operator identity/contact strings, common production secret variable names, `localhost:3000`, `TODO`, `FIXME`, or the phrase “internal only.” This does not replace source-secret scanning or authenticated authorization tests.
- Public robots rules allow content pages and disallow `/api/` and `/workspace/`. The sitemap itself lists 24 canonical content routes; generated OG-image routes and private account pages are not indexed as content pages.

## Route-by-route review

| Route(s) | Content and claim check |
| --- | --- |
| `/`, `/product` | Both describe bounded observation and evidence. The homepage makes the synthetic sandbox clear; the product hero avoids claiming that Bergscope deletes data. The architecture panel calls available 2.0 operations shipped and separates future exploration. |
| `/about`, `/contact`, `/events` | About explains the product boundary; contact asks for useful context without credentials/customer data; events do not imply scheduled events that are not on the calendar. |
| `/pricing` | Three packages show the same run/table/monitor caps enforced in backend code: Design Partner 10/25/2, Platform 30/100/10, Enterprise 150/500/50. Pricing copy says Design Partner scope is one agreed S3 prefix. No SLA is advertised. |
| `/docs` | Current product docs say 2.0; this is the customer-facing version, distinct from Python/npm package version `0.1.0`. Current source documents scoped capture, API permissions, plan limits, failure behavior, report limits, and monitor workflows. Grouped-incident behavior and its API endpoints are live. |
| `/blog`, `/blog/[slug]`, `/guides/iceberg-orphan-files`, `/guides/iceberg-snapshot-retention` | Technical material explains reachability, snapshot retention, object versions, and cleanup cautions. Recommendations remain human-reviewed; no page recommends deleting solely from an orphan classification. |
| `/calculator` | Results are illustrative estimates, not invoices or guaranteed savings; assumptions and excluded costs must stay beside the result. |
| `/reports/[scenario]`, `/verify` | Reports are synthetic public examples. A signature/fingerprint supports integrity checks; it does not prove source inventory completeness, deletion by an independent party, or an external timestamp without a trusted timestamp token. |
| `/trust` | Describes read-only acquisition and evidence limits. It does not claim that every customer-provided IAM policy is correct or technically write-protected unless verified. |
| `/privacy`, `/cookies`, `/terms`, `/refund-policy`, `/grievance` | These pages state the software-service, privacy/analytics, billing/refund, and grievance channels. The operator’s real name, locality, and phone do not appear in the checked public HTML. Public legal disclosures still warrant review by India-qualified counsel for this merchant-of-record/service arrangement. |
| `/workspace`, `/workspace/signup` | Account entry and signup pages are not in the public sitemap. They present authentication/workspace setup and plan selection. No signup, OAuth authorization, or charge was created during this sweep. |

## Version and roadmap consistency

- Public product version is **Inspector 2.0** and docs say **2.0 current**. Package versions such as `0.1.0` are software artifact identifiers, not the public product version.
- Public roadmap language says scope and timing are uncommitted. It now states that comparable monitor history, read-only preflight, governed review, signed review packets, and grouped recurring incidents exist in 2.0.
- 3.0 remains a roadmap label for future validated work such as broader connector coverage, lifecycle context, cross-scope analysis, and expanded review controls. The public site must not describe those as available until implemented and verified.
- “Recovery” means identifying and estimating review candidates. Bergscope does not restore or delete customer objects.

## Motion and responsive pass

- Interactive transitions use a shared easing curve and mostly 180–240 ms timing; hover lift and image zoom are kept small. The more prominent button sheen was shortened and softened.
- A final site-wide `prefers-reduced-motion` rule now applies after all component-specific CSS so later declarations cannot accidentally re-enable long motion for visitors who request reduced motion.
- Local production build checks at 390 px width showed no horizontal overflow on `/` or `/docs`; reduced-motion emulation reduced animation and transition durations to `0.01 ms` and changed smooth scrolling to `auto`.
- The isolated Playwright session reported no console errors on the inspected local home/docs pages. The historical 401 from another open tab was not part of those local pages.

## Changes deployed in release `80ed385`

- Added durable grouped monitor incidents keyed by workspace, monitor, and alert type, with occurrence count, first/last-seen, latest run, acknowledgement, and resolution state.
- Repeated alerts retain per-run records but stop sending duplicate opt-in email while the incident remains active. Only a complete successful observation can resolve absent conditions; failed or coverage-incomplete runs leave them open. A later recurrence opens a new incident.
- Added workspace API read/acknowledgement routes and an incident view with latest-run navigation and per-run alert history.
- Updated public documentation, README, home architecture, and roadmap summary to describe the feature accurately.
- CI passed unit/API tests, Docker Compose startup and migrations, live/billing/timestamp integration, Playwright E2E, lint, typecheck, and the Next production build. The production API recorded migration `015_alert_incidents.sql`; both incident tables exist, all four Bergscope containers are healthy, and all 24 sitemap pages plus `/api/health` returned 200/ready after deployment.
- The Hostinger API deployment call failed with Cloudflare error 1010, which explicitly prohibits retrying that API. Deployment was recovered using the existing Tailscale SSH route and the VPS's existing Compose project and environment; no credentials were changed.

## Remaining customer-proof gaps

1. Complete a customer-approved pilot against a low-sensitivity Iceberg scope and confirm capture coverage, cost assumptions, run limits, incident handoff, and report interpretation with the user.
2. The owner confirms Dodo live checkout works, but this review did not buy a plan or replay a provider-signed production webhook. Do not create a live charge merely to produce evidence.
3. A public health response and GitHub provider flag do not prove a complete login callback, scheduled scan, alert email delivery, or paid plan transition.
4. Compare a real customer’s measured candidate storage and review labor against the selected subscription price before making an ROI claim. The public synthetic sample is not customer ROI.
5. Collect candid product feedback after the user completes a useful workflow. Do not fabricate ratings, reviews, customer names, savings, or social proof.
# Analytics navigation measurement

The site sends consented page views for pathname changes without query strings or fragments.
In the GA4 web data stream, disable “Page changes based on browser history events” under
Enhanced Measurement to prevent duplicate automatic history events. Verify navigation in
DebugView after changing the setting. See [Google’s pageview guidance](https://developers.google.com/analytics/devguides/collection/ga4/views).
