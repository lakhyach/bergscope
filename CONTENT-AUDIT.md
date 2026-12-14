# Bergscope public-content audit

**Reviewed:** 2026-12-15
**Scope:** Public web routes and the workspace/API statements represented in the website source. This is a content and consistency review, not legal advice or a full authenticated customer acceptance test.

## Changes made in this review

- Fixed the documentation sidebar's broken Evidence model anchor and grouped its workflow topics more clearly.
- Added the API upload size, expanded-bundle size, table ceiling, response behavior, and key-permission details after comparing the documentation with the API implementation.
- Clarified the documentation's most-recent-key-use wording and removed the inaccurate statement that the key list has no per-key usage information.
- Reframed storage “recovery” copy as candidate identification and cost estimation. Bergscope reports evidence; it does not perform object recovery or deletion.
- Kept the architecture panel's visual treatment while changing its 3.0 roadmap text to distinguish future continuous operations from the evidence analysis that exists today.
- Aligned the product-page hero badge with the documentation's current 2.0 label; the CLI and web package version `0.1.0` is a separate release identifier.
- Added an explicit sign-in/signup notice when GitHub OAuth is disabled so visitors understand why email/password is the available method.

## Page-by-page review

| Route | Review |
| --- | --- |
| `/` and `/product` | Core positioning is understandable and consistent with Apache Iceberg storage evidence. Hero copy now makes clear that Bergscope estimates recovery candidates rather than recovering bytes. The product page intentionally reuses the home composition with product-specific metadata. |
| `/docs` | Expanded navigation and API reference. The single current documentation version is shown because there is no published archive of older Bergscope docs; the selector must not imply unsupported historical versions. |
| `/blog` and `/blog/[slug]` | Editorial material is technical and bounded. Claims about Iceberg and object-store behavior should continue to link to primary references and avoid implying Bergscope is an auditor or cleanup executor. |
| `/guides/iceberg-orphan-files`, `/guides/iceberg-snapshot-retention` | The guidance distinguishes snapshot expiration, object versions, observed scope, and human review. It does not recommend deletion based only on an orphan candidate. |
| `/events` | Copy clearly says sessions are by request and that no public dates are scheduled. This avoids presenting proposed sessions as confirmed events. |
| `/calculator` | The estimate is a planning aid, not an invoice or a guaranteed recovery amount. Keep the assumptions and excluded cost components visible next to the result. |
| `/reports/[scenario]`, `/verify` | Sample reports are synthetic; signature verification supports integrity and issuer-key checks, not completeness of source inventory or an independent timestamp unless an external TSA token is supplied. |
| `/trust`, `/about` | Trust copy describes the read-only acquisition boundary and the limits of a capture. Avoid expanding “read-only” into a claim that every third-party credential is technically incapable of writes unless the configured IAM policy is enforced and reviewed. |
| `/contact` | Contact form asks for enough context without inviting secrets or customer data; the support channel is email. |
| `/privacy`, `/cookies`, `/terms`, `/refund-policy`, `/grievance` | Source pages are linked in the footer and Dodo checkout policy fields, and describe analytics consent, recurring billing, cancellation, grievance handling, and evidence limits. Source copy uses the Bergscope support email and omits the operator’s personal name, street address, and phone number at the operator’s request. The public site still serves the previous build and needs a deployment for these edits to take effect. This is a technical content check, not legal advice. |
| `/workspace`, `/workspace/signup` | Account and plan flows describe workspace creation and checkout. Their full success paths create customer/account/payment state and were not replayed against production in this content review. |

## Fresh consistency findings

- **Product version labels:** the documentation selector says `2.0 (current)`, the product hero previously said `Bergscope Inspector 1.0`, and the architecture roadmap marks the next operational themes as planned for `3.0`. Source now says `Bergscope Inspector 2.0`; the public site still serves the previous build, so deployment is required for the change to appear live. The planned 3.0 roadmap remains future-facing. The Python CLI and web package metadata still report technical package version `0.1.0`, which is not the public product label.
- **GitHub authentication:** before the Hostinger environment update, the production `GET /api/auth/providers` endpoint returned `github: false`, so the UI hid the provider button. The existing GitHub OAuth client ID and secret were added to the Hostinger Compose environment and redeployed without rotation. After deployment, `/api/auth/providers` returned `github: true`, `/api/auth/github` redirected to GitHub with the expected callback, and the live workspace showed “Continue with GitHub.” No GitHub authorization or account creation was completed during verification.
- **Source versus production:** commit `ee3f21f` contains newer monitor history, governed review, alert acknowledgement, API-key scope/usage, worker recovery, updated docs, and privacy corrections. Public HTTP checks on 15 December still found the previous personal-detail text and did not find the `2.0` badge. Hostinger showed the existing four containers running, but this Git push did not redeploy their images. Do not describe these changes as live until a source-backed image build is deployed and checked.

## Product-claim consistency

- **Evidence, not deletion execution:** Bergscope analyzes submitted or captured metadata and object listings, classifies evidence, and exports reports. It does not delete objects or restore them.
- **API keys:** keys are workspace-bound, stored as digests, and have a 1–365 day expiry for newly created keys (90 days by default). They can upload an offline bundle and read workspace data. They cannot create keys, administer the workspace, configure monitors, or start live cloud scans. There are no custom key scopes yet.
- **Plan limits:** published caps are 10/30/150 monthly evidence runs, 25/100/500 tables per capture, and 2/10/50 scheduled monitors for Design Partner/Platform/Enterprise. Backend caps correspond to those numbers. Design Partner workspaces bind on the first accepted scan or monitor to one bucket/prefix and reject a different one while the subscription is active. Production database readback on 14 December 2026 confirms migration `007_design_partner_scope.sql` is applied. The entitlement limits and scope rules have local test coverage. The owner confirms Dodo live payments work and the webhook secret has been added; this review did not create a test purchase or simulate provider webhooks.
- **3.0 roadmap:** continuous drift history, governed review, and expanded audit exports are described as future themes. Scope and timing remain uncommitted.
- **Analytics:** analytics is optional and consent-gated. A real conversion event requires a real user action; do not manufacture a purchase or lead event to populate reports.
- **Search/indexing:** `llms.txt`, sitemap, canonical metadata, and search-console registrations improve discovery signals but do not guarantee indexing, AI answers, impressions, or customer acquisition.

## Open launch items

1. **Legal review:** the operator asked that personal name, postal address, and phone be removed from public pages, footer, and organization structured data. They are no longer present in the web app route source. Whether a business address or other operator disclosures are required for this service and merchant-of-record arrangement should be confirmed with India-qualified counsel before relying on the current minimal public contact details.
2. **Billing proof:** the owner confirms Dodo live payments work. Dodo’s “Active products” count represents active subscribers, not a product-configuration health state. No test charge or fake subscription should be created to validate checkout.
3. **Plan scope enforcement:** source binds an active Design Partner workspace to the first accepted scan or monitor bucket/prefix; later requests for another prefix are rejected and the scope is cleared when the subscription is no longer active. The production migration is applied. The owner later confirmed the Dodo webhook secret was added and live payments work. This audit did not create a test purchase or replay a customer checkout; retain that limit when describing payment verification.
4. **Operational support promises:** the Enterprise plan's “support” language should name the actual channel and avoid a response-time/SLA promise unless one is staffed and tracked.
5. **Production event evidence:** on 14 December, a fresh isolated browser session confirmed GA4 sends no tag or request before consent, and after test consent loaded `G-B4ZE9MT6D4` and received a `page_view` HTTP 204. Search Console shows a verified domain property, sitemap success (24 discovered), and homepage indexed. Bing live URL inspection says the homepage can be indexed; stored index still says discovered but not crawled. Crawl and ranking remain external behaviors.
6. **Production integration configuration:** a Hostinger environment readback on 14 December reported missing `DODO_WEBHOOK_SECRET`, `RESEND_API_KEY`, and `EMAIL_FROM`; the owner subsequently confirmed the Dodo webhook secret was added. Those earlier Dodo and email observations are historical and were not revalidated in this review. GitHub OAuth was enabled in the Hostinger Compose runtime as described above. No live checkout, contact message, or OAuth account was created during this check.

## Evidence checked

- Source text and route metadata in `apps/web/app`.
- Workspace key and scan authorization in `services/iceberg_ledger/access.py` and `services/iceberg_ledger/api.py`.
- Upload limits and bundle validation in `services/iceberg_ledger/bundle.py`.
- Plan caps in `services/iceberg_ledger/billing.py` and monitor creation in `services/iceberg_ledger/api.py`.
- User-confirmed Dodo interpretation and previously recorded production indexing/analytics checks in `GEO-AUDIT-REPORT.md`.
