# Bergscope search, analytics, and AI-discovery audit

Audit date: 2026-12-11  
Scope: public production website at https://bergscope.com, search console signals visible in the connected browser tabs, and a live synthetic sandbox/report-verification journey.

## Verified status

- The public homepage, product page, contact page, documentation, policies, guides, sample report, verifier, `/llms.txt`, `robots.txt`, sitemap, and health endpoint returned successful responses during the production route check.
- The homepage exposes WebSite, Organization, and SoftwareApplication structured data, a canonical URL, a descriptive title/summary, and the brand-only Open Graph image.
- `https://bergscope.com/sitemap.xml` is submitted successfully in Google Search Console and Bing Webmaster Tools. The Google sitemap report showed 15 discovered pages; Bing showed 23 discovered URLs. Counts can differ because the tools discover URLs differently.
- Google’s live URL test and Bing’s live URL test both said the homepage can be crawled/indexed. Google still showed an inspected `/blog` URL as unknown/not indexed, with an indexing request already recorded. Bing’s URL inspection showed the homepage as discovered but not crawled. These are indexing delays/statuses, not proof of a site-wide crawl failure.
- GA4 Realtime contained recent `session_start` and `user_engagement` events for the Bergscope Web property. It showed no active users at the exact inspection moment. The production app loads optional analytics only after consent.
- A non-destructive live Playwright journey passed for the synthetic sandbox: findings, lineage, signed JSON/HTML/PDF exports, and report verification. No real customer data, payment, or email send was used.
- The required production app, database, cache, Dodo, email, and GA configuration keys were present in the ignored production environment file. Secret values were not printed. Optional unused providers and customer-supplied MinIO settings remain unset.
- `/llms.txt` is live, valid Markdown, and links to product, docs, operational guides, policies, sample evidence, and verification. It describes scope limits and the synthetic nature of public examples.
- The homepage and product pages now use separate brand-only Open Graph images. Both production image routes return 1200×630 PNGs; the homepage preview canvas was visually checked after a rendering fix so the logo and tagline fill the complete image.
- Commit `ba3baf0` is deployed to the Bergscope web container. The final GitHub Actions run passed Python, lint, typecheck, production build, integration, and full Playwright checks.

## Content and crawler checks

- The homepage extraction heuristic scored 48/100 for *citability*. This is a heuristic from the audit tool, not a Google score, ranking forecast, or measure of product quality. It points to a practical content opportunity: add more concise, independently understandable explanations and original evidence to public technical pages.
- The same checker marked bot access as “partially blocked” because robots rules exclude `/workspace/` (and API/private routes). This is intentional. Public pages remain available to crawlers; private workspaces and APIs should stay excluded.
- The homepage H1 now contains a text separator between its two visual lines so assistive technologies and text extraction do not merge the sentences.
- Benchmark claims used in public copy should retain their fixture context. The checked-in `BENCHMARKS.md` reports 15,007 inventory versions, 9,504 true-positive leaks with zero false positives/negatives, and a 0.3695-second median reconciliation across five runs on a local loopback MinIO fixture. It is not a production customer benchmark and excludes UI, PDF export, and cross-region latency.

## Next actions

1. Keep the live site, legal disclosures, and public product claims aligned as product capabilities change.
2. Keep requesting indexing only for important URLs that remain excluded after Google/Bing recrawl; do not treat URL inspection as a ranking control.
3. Publish original Iceberg operational material with reproducible examples, clear scope and limitations, author/date metadata, and links to source code/benchmarks.
4. Monitor GA4 consented traffic and Search Console/Bing query and page reports over time. A single realtime snapshot is not an engagement baseline.
5. Review Dodo’s public policy URL fields whenever policy paths change. The currently configured Terms, Privacy, and Refund URLs match the live routes.
6. Obtain India-specific legal advice before claiming full legal compliance. The operator has chosen not to publish a street address; this audit does not certify that the current public operator/contact disclosures satisfy every applicable e-commerce or consumer rule.

## Limits

No change can guarantee a top search position, discovery for every query, AI assistant citations, traffic, conversions, or revenue. `llms.txt` is an optional community convention and is not a substitute for crawlable public content, technical SEO, editorial authority, or external recognition. Google and Bing decide independently whether and when to index pages; AI products use different crawling and retrieval policies.

---
*Report generated by geo-seo-auditor | SaaS Growth Marketing Skills*  
*GitHub: github.com/ekinciio/saas-growth-marketing-skills*
