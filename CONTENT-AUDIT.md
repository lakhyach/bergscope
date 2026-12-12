# Bergscope public-content audit

**Reviewed:** 2026-12-13  
**Scope:** Public web routes and the workspace/API statements represented in the website source. This is a content and consistency review, not legal advice or a full authenticated customer acceptance test.

## Changes made in this review

- Fixed the documentation sidebar's broken Evidence model anchor and grouped its workflow topics more clearly.
- Added the API upload size, expanded-bundle size, table ceiling, response behavior, and key-permission details after comparing the documentation with the API implementation.
- Clarified the documentation's most-recent-key-use wording and removed the inaccurate statement that the key list has no per-key usage information.
- Reframed storage “recovery” copy as candidate identification and cost estimation. Bergscope reports evidence; it does not perform object recovery or deletion.
- Kept the architecture panel's visual treatment while changing its 3.0 roadmap text to distinguish future continuous operations from the evidence analysis that exists today.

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
| `/privacy`, `/cookies`, `/terms`, `/refund-policy`, `/grievance` | Pages are present, linked in the footer, and describe online delivery, analytics choice, billing, and email grievance handling. Legal classification and public operator contact disclosures remain a launch decision for qualified counsel; see open items below. |
| `/workspace`, `/workspace/signup` | Account and plan flows describe workspace creation and checkout. Their full success paths create customer/account/payment state and were not replayed against production in this content review. |

## Product-claim consistency

- **Evidence, not deletion execution:** Bergscope analyzes submitted or captured metadata and object listings, classifies evidence, and exports reports. It does not delete objects or restore them.
- **API keys:** keys are workspace-bound, stored as digests, and have a 1–365 day expiry for newly created keys (90 days by default). They can upload an offline bundle and read workspace data. They cannot create keys, administer the workspace, configure monitors, or start live cloud scans. There are no custom key scopes yet.
- **Plan limits:** published caps are 10/30/150 monthly evidence runs, 25/100/500 tables per capture, and 2/10/50 scheduled monitors for Design Partner/Platform/Enterprise. Backend run, table, and monitor caps correspond to those numbers. The Design Partner “one scope” service promise is not currently enforced as a distinct-prefix quota; confirm and implement that before treating it as a hard technical entitlement.
- **3.0 roadmap:** continuous drift history, governed review, and expanded audit exports are described as future themes. Scope and timing remain uncommitted.
- **Analytics:** analytics is optional and consent-gated. A real conversion event requires a real user action; do not manufacture a purchase or lead event to populate reports.
- **Search/indexing:** `llms.txt`, sitemap, canonical metadata, and search-console registrations improve discovery signals but do not guarantee indexing, AI answers, impressions, or customer acquisition.

## Open launch items

1. **Public legal contact details:** the legal pages identify the operator and email but no postal business correspondence address or customer-care phone. An online-only product is not automatically outside rules that cover digital services. The India Consumer Protection (E-Commerce) Rules text includes digital products/services and lists a principal geographic address and customer-care/grievance contact details; whether the rules apply to this specific B2B SaaS and which disclosures are required needs Indian counsel. Do not invent or publish a residential address or phone number without the operator's direction.
2. **Billing proof:** the owner confirms Dodo live payments work. Dodo’s “Active products” count represents active subscribers, not a product-configuration health state. No test charge or fake subscription should be created to validate checkout.
3. **Plan scope enforcement:** the Design Partner one-scope promise is not a distinct-scope limit in the backend today. Either enforce the intended scope count or explicitly make it a jointly agreed service scope rather than an automated entitlement.
4. **Operational support promises:** the Enterprise plan's “support” language should name the actual channel and avoid a response-time/SLA promise unless one is staffed and tracked.
5. **Production event evidence:** GA4, Search Console, and Bing setup has been checked; Search Console and Bing accepted the sitemap and surfaced the expected 23 URLs. Actual post-consent analytics and organic crawl/indexing are ongoing external behaviors, not installation checks that can be completed with synthetic events.

## Evidence checked

- Source text and route metadata in `apps/web/app`.
- Workspace key and scan authorization in `services/iceberg_ledger/access.py` and `services/iceberg_ledger/api.py`.
- Upload limits and bundle validation in `services/iceberg_ledger/bundle.py`.
- Plan caps in `services/iceberg_ledger/billing.py` and monitor creation in `services/iceberg_ledger/api.py`.
- User-confirmed Dodo interpretation and previously recorded production indexing/analytics checks in `GEO-AUDIT-REPORT.md`.
