# Bergscope GEO and Search Readiness Audit

**Date:** 2026-12-28
**Target:** https://bergscope.com
**Scope:** Public URL crawl, rendered page metadata, structured data, robots.txt, sitemap, llms.txt, Google/Bing search visibility, Google AI Mode, and current production health. This is a technical snapshot, not a ranking, customer-conversion, or AI-citation guarantee.

## Summary

**Heuristic GEO readiness: 60/100 (Fair).** This manual six-dimension score is an estimate, not a search-engine metric. The bundled citability script measured 57/100 across two extracted paragraphs; it does not inspect page ranking or model citation likelihood. Current checks show Google returns Bergscope first for the exact branded query `"Bergscope" Apache Iceberg`; the same query returns Bergscope-related third-party pages in Bing, but bergscope.com was not among the visible first-page results. Search Console reports 6 impressions and 0 clicks in its Generative AI features report for the selected three-month window. The 28 URLs in the sitemap all returned HTTP 200. The most urgent commercial issue is that production API health is degraded by a database provider quota rejection.

| Dimension | Estimate | Evidence and limits |
|---|---:|---|
| AI citability and visibility (25%) | 57 | Automated extraction scored two paragraphs at 57/100. Search Console’s Generative AI report currently shows 6 impressions and 0 clicks in the selected three-month window; it lists the homepage and About page. A previous personalized Google AI Mode check cited the homepage and guides, which is not stable citation frequency. |
| Brand authority signals (20%) | 35 | Organization JSON-LD points to GitHub, LinkedIn, and SaaSHub. This establishes declared profiles, not independent endorsement, review volume, backlink quality, or customer proof. |
| Content quality and E-E-A-T (20%) | 68 | Product, docs, blog, guides, calculator, sample reports, and trust pages are published with bounded claims. Independent customer case studies and named technical review evidence were not found in this pass. |
| Technical foundations (15%) | 70 | All 28 sitemap URLs returned HTTP 200 and each had a title, meta description, and canonical. Sitemap, robots.txt, and llms.txt were present. API health currently returns 503 because its database is unavailable. Core Web Vitals and live GSC query metrics were not measured. |
| Structured data (10%) | 85 | Homepage HTML contains WebSite, Organization, and SoftwareApplication JSON-LD. Structured data does not guarantee rich results or a knowledge panel. |
| Platform optimization (10%) | 65 | Google returned the official domain first for the exact query `"Bergscope" Apache Iceberg`, followed by several official routes. Bing’s fresh exact-query check reported 87 results and showed LinkedIn and SaaSHub in the visible first page; the official domain was not visible there. AI crawlers are allowed on public pages; `/workspace/` is intentionally excluded. |

## Current live evidence

- **Public crawl:** The live sitemap contains 28 URLs. A fresh check on 28 December returned HTTP 200 for all 28. This proves route availability, not user success or ranking.
- **Google Search:** A fresh browser check for the exact query `"Bergscope" Apache Iceberg` showed bergscope.com first, followed by the official About page, an orphan-file guide, a storage-cost guide, the blog and docs. This confirms visibility for this branded query only. It does not establish broad non-brand rankings or conversions.
- **Google Search Console:** The verified `sc-domain:bergscope.com` Generative AI report is set to the three-month view, last updated 2.5 hours before inspection. It reports 6 impressions, 0 clicks and 0% CTR. The page table includes the homepage and `/about`; no AI clicks are recorded. The live sitemap contains 28 URLs and all 28 returned HTTP 200 in the current route check. Counts and reports may lag live searches.
- **Google AI Mode:** A previous direct “What is Bergscope and what problem does it solve for Apache Iceberg teams?” query described the read-only storage and deletion-evidence workflow and cited the homepage plus product guides. It also generated detailed capability and pricing claims that were not all independently validated; do not treat that response as product specification. Current Search Console AI report has impressions but no clicks.
- **Bing Search:** A fresh browser check for the exact query `"Bergscope" Apache Iceberg` reported 87 results and showed LinkedIn and SaaSHub among the first visible results; bergscope.com was not visible in that first page. This is a localized/personalized snapshot, not a rank tracker. Bing’s `site:` check previously triggered a challenge, and authenticated Webmaster Tools ownership/indexing state is still unverified.
- **IndexNow submission:** The public root key file is reachable and its text exactly matches the key configured in `scripts/notify-indexnow.py`. A fresh 28-URL POST to `api.indexnow.org` and one canonical-root GET to Bing’s IndexNow endpoint both returned HTTP 403 with `UserForbiddedToAccessSite` / “verify the site using the key”. An explicit `keyLocation` produced the same response. This means the recent URLs were **not accepted**. The available Bing Webmaster tab is signed out, so authenticated site verification and URL-submission fallback could not be checked. The release workflow runs IndexNow notifications with `continue-on-error`; this must not be treated as successful indexing notification.
- **Bing Copilot:** It answered the same product question and cited LinkedIn and SaaSHub, not the official domain directly. Authenticated Bing Webmaster Tools URL inspection and sitemap status remain unverified.
- **AI crawler policy:** The crawler checker marked 21 user agents as partially blocked only because `/workspace/` is excluded. That is an appropriate private-account boundary; do not remove it to expose authenticated workspace routes. Public pages are not shown as blocked by robots.txt.
- **llms.txt:** Present and structurally valid, with 100% recommended-element coverage under the bundled validator. The file describes product pages, guides, policies, synthetic examples, and product limits. This is an optional discovery aid and does not guarantee AI use.
- **Structured data:** The rendered homepage contains `WebSite`, `Organization`, and `SoftwareApplication` nodes. No schema errors were reported by the local fetch script; a search-engine rich-result eligibility test was not performed.

## Production service status

`https://bergscope.com/api/health` returns HTTP 503 with `status: degraded`, `database_state: unavailable`, and worker/Redis reported unknown in the degraded response. On the VPS, the API container is unhealthy while the web, worker, and scheduler containers are running. Recent API logs repeatedly contain Neon’s quota rejection. Public marketing routes can still return 200 while database-backed account and workspace workflows are unavailable. This is a customer-impacting production incident, not a search-indexing defect.

The deployment workflow uses `docker compose up --wait` and then checks `/api/health`; it is designed to fail when API health is unhealthy. The latest recorded publish run for commit `53a5104` succeeded on 24 December, before the current degraded health check. No provider plan or billing change was made as part of this audit.

## Local content improvement prepared

The homepage hero heading was changed to a single complete text node so heading extraction preserves the space between its sentences. A new compact “What is Bergscope?” answer explains the supported read-only review, metadata bundle path, scope and permission limits, signed workpapers, and the fact that Bergscope does not read table rows or delete/restore customer objects. The new passage is 142 words. The local production build extraction returned the full heading text and a 57/100 citability heuristic score across two paragraphs.

Local checks passed: ESLint, TypeScript, and Next.js production build. This copy change is **not deployed**. The live deployment remains gated by the database health issue; local success does not establish production behavior.

## Priorities

1. **Restore database availability.** Resolve the Neon project/account quota in its provider dashboard, then confirm API health and a real signed-in workspace workflow. Do not hide the degraded health response or treat the running web container as service readiness.
2. **Deploy the local content change after health recovers.** Confirm the homepage hero heading, answer text, structured data, and public route responses from production HTML.
3. **Repair Bing URL notification and verify the property.** Resolve the IndexNow 403 through an authenticated Bing Webmaster property check or replace the key only after verifying the new key file from the public origin. Then submit recently changed public URLs and confirm Bing accepted them; do not repeatedly submit unchanged sitemap URLs.
4. **Measure real discovery and conversion.** Review Search Console query impressions/CTR and consented GA4 funnel events. Track qualified visit → workspace → first complete customer report → monitor/review → paid plan. Search visibility alone does not establish product-market fit or revenue.
5. **Earn authority through verified customer outcomes.** Publish a case study only after a real pilot, with customer permission and independently checkable scope/results. Do not manufacture reviews, comments, upvotes, or savings claims.
6. **Measure performance separately.** Run PageSpeed Insights or CrUX checks for mobile and desktop. This audit did not measure field Core Web Vitals or backlink data.

---
*Report generated by geo-seo-auditor | SaaS Growth Marketing Skills; updated with fresh Google, Bing, and sitemap observations on 28 December 2026.*
*GitHub: github.com/ekinciio/saas-growth-marketing-skills*
