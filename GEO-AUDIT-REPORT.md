# Bergscope GEO and Search Readiness Audit

**Date:** 2026-12-12
**Target:** https://bergscope.com
**Scope:** Public homepage and discovery resources, AI crawler access, analytics property, Google Search Console, Bing URL inspection, and relevant product/legal readiness signals. This is a technical audit, not a ranking or legal-compliance guarantee.

## Summary

**Heuristic GEO readiness: 61/100 (Fair).** This is a manual estimate using the bundled skill's six weighted dimensions. It is not a search-engine score. The bundled citability script returned 48/100 but analyzed only one 31-word pricing fragment, so it is not representative of the site's full page content. The crawler checker marked all 21 tokens “partially blocked” because `/workspace/` is intentionally disallowed; private account routes should remain excluded. Public URLs are crawlable.

| Dimension | Estimate | Evidence and limits |
|---|---:|---|
| AI citability and visibility (25%) | 48 | The homepage has a clear product proposition and descriptive headings. Automated extraction found only one content block, so the tool score is narrow. More self-contained answer passages and independently verifiable evidence would help. |
| Brand authority signals (20%) | 35 | The site identifies the product and operator, but public independent references, established brand profiles, and backlink data were not measured in this audit. |
| Content quality and E-E-A-T (20%) | 58 | Public product, documentation, guides, blog, policy, and evidence-limit pages exist. Add named technical authors/reviewers and citations to primary Iceberg/cloud documentation where claims depend on external behavior. |
| Technical foundations (15%) | 90 | HTTPS works with TLS 1.3 and a currently valid Let's Encrypt certificate; HSTS and `X-Content-Type-Options: nosniff` are present. Root, legal routes, health, robots, sitemap, and `llms.txt` returned HTTP 200. Field Core Web Vitals were not measured. |
| Structured data (10%) | 85 | Homepage includes `WebSite`, `Organization`, and `SoftwareApplication` JSON-LD. This does not guarantee a knowledge panel or rich result. |
| Platform optimization (10%) | 88 | Public pages are allowed by robots rules; sitemap is submitted to Google; Bing's live test says the homepage can be indexed. Bing's index report still says “Discovered but not crawled.” |

## Verified status

- **Google Analytics 4:** The Bergscope Web property is receiving data. After explicitly allowing optional analytics in the site's privacy dialog, one live synthetic sandbox scan produced one `sandbox_scan_completed` event in Realtime. This was QA traffic, not a customer or conversion. Earlier dashboard totals may include owner/agent QA and are not evidence of organic acquisition. No signup or paid-conversion event has been confirmed.
- **Google Search Console:** `https://bergscope.com/sitemap.xml` is successful, last read 2026-12-12, with 23 discovered pages and 0 videos. The homepage inspection says “URL is on Google” and “Page is indexed.” The site-wide Page indexing report is still processing.
- **Bing Webmaster Tools:** Live URL inspection says the homepage can be indexed and reports no SEO/GEO issues. Bing Index says “Discovered but not crawled,” so it is not yet eligible to appear in Bing results. An indexing request was submitted earlier; avoid repeated submissions while Bing processes it.
- **Robots and `llms.txt`:** `robots.txt` allows public crawling and disallows `/api/` and `/workspace/`. `llms.txt` returns 200 and passed the bundled validator (valid Markdown, 100% recommended-element coverage). This file is a low-cost discovery aid with debated adoption; it does not cause AI systems to index or cite the site.
- **Sitemap crawl check:** All 23 URLs currently listed in the production sitemap returned HTTP 200 during this audit.
- **Public production routes:** After deploying commit `1a85f3c`, the homepage, product/about/contact/docs/blog/events pages, `/api/health`, `robots.txt`, `sitemap.xml`, `llms.txt`, `/privacy`, `/terms`, `/refund-policy`, `/cookies`, `/grievance`, `/trust`, and `/verify` returned HTTP 200. `/api/health` returned `ready`; the sitemap contains 23 URLs. HSTS, `nosniff`, CSP, and `X-Frame-Options: DENY` were present. A request carrying an unrelated Origin received no `Access-Control-Allow-Origin` response.
- **Subscription entitlement enforcement:** Backend plan limits now match the three published Dodo subscriptions: Design Partner 10 runs/month, 25 tables/capture, 2 scheduled monitors; Platform 30/100/10; Enterprise 150/500/50. The API exposes those limits, enforces monthly run and monitor caps, validates table counts on offline uploads and captured reports, and reports clear over-limit responses. Dodo product descriptions were updated to state the same caps and plan inclusions; prices and product availability were not changed. Local regression coverage passes 30 tests. This verifies configured enforcement paths, not a live paid-workspace checkout or webhook delivery.
- **Dodo Payments:** The verification dashboard now says “Live payments are active,” and product, identity, and bank verification each show “Approved.” The live product list shows 3 subscriptions ($299, $499, $1,499 monthly) but 0 products in its “Active — Customers can buy these” count. Existing product checkout previews/links were reviewed without entering a customer email or submitting payment; the authenticated app checkout and a real webhook delivery remain unverified. The products' descriptions list the matching run, table-per-capture, and monitor limits. The zero-active count is an unresolved dashboard signal even though Dodo says live payments are active, so don’t treat the integration as fully payment-validated. The ignored production environment is configured with the Dodo API key, webhook secret, all three plan IDs, and live mode; values were not printed or rotated. The webhook endpoint is configured, but has no confirmed delivery attempt. An [official ED press release dated 30 November 2026](https://enforcementdirectorate.gov.in/media/press-release-documents/bc358125-9559-4c50-a8b3-b849aa59b1a5_Draft%20Press%20release_1.pdf) reports searches under FEMA Section 37 and alleges Dodo's India-facing MoR model collected overseas client payments for Indian customers and remitted proceeds to India; it says investigation is ongoing. This is an allegation under investigation, not a final adjudication. Obtain Indian FEMA counsel's assessment and written provider clarification before relying on this route for sales.
- **Legal notices:** Privacy, terms, refund/cancellation, cookies, and grievance pages are live and name Lakhyajit Changmai as operator/grievance officer, with `hello@bergscope.com` as the contact channel. The operator has declined to publish a street address; a public correspondence address is therefore not present.

## Highest-impact next steps

1. Ask Dodo why the product dashboard says 0 active when verification says live payments are active. Before customer launch, test the authenticated Bergscope checkout and a signed webhook using a disposable test workspace; do not submit a live charge during QA.
2. After GA4 receives the real `workspace_signup_completed` and/or successful paid conversion events, mark the correct event as a key event. The synthetic sandbox event should remain an engagement event, not a conversion.
3. Keep the 23-URL sitemap submitted. Recheck GSC's Page indexing report and Bing URL Inspection after their crawl cycles; neither can be forced to rank or crawl immediately.
4. Publish primary-source-cited technical guides and benchmark methodology. Clearly label synthetic examples and avoid presenting synthetic scans or test traffic as customer outcomes.
5. Add author/reviewer identity and dated revision history to technical articles, and strengthen real brand references through accurately maintained GitHub and professional profiles. Do not create fake reviews, ratings, customer logos, or adoption claims.
6. Review India-localized checkout totals against public USD plan cards. Dodo currently displays GST-inclusive totals of ₹33,883.68, ₹56,004.62, and ₹166,604.93 per month for the three plans. Ensure tax/currency expectations are clear before customer acquisition.
7. Decide on an acceptable business correspondence address with a qualified advisor. India's Consumer Protection (E-Commerce) Rules list a principal geographic address among displayed information for covered e-commerce entities; whether and how the rule applies to this B2B SaaS/MoR setup needs case-specific advice. A support email alone may not satisfy that requirement.
8. Confirm the payment-provider path with Indian FEMA counsel. Paddle's seller eligibility currently lists unsupported countries and does not list India; Stripe India is invite-only for new accounts and has specific export requirements; Lemon Squeezy's official docs say it is no longer accepting new sign-ups and will shut down on 31 March 2027. Treat account eligibility and product approval as separate checks.

## Limits

Search position, indexing time, knowledge panels, AI summaries, citations, user engagement, and sales are controlled by external platforms and audience demand. No `llms.txt`, keyword list, schema block, sitemap submission, or dashboard setup guarantees visibility, a “top” position, or revenue. This audit did not measure real Core Web Vitals/backlinks, send a customer-facing message, create an account, contact Dodo support, or charge a payment method. The local Python regression suite passed 30 tests on 2026-12-12; this does not replace live payment and webhook acceptance testing.

---
*Report generated by geo-seo-auditor | SaaS Growth Marketing Skills*
*GitHub: github.com/ekinciio/saas-growth-marketing-skills*
