# Bergscope launch day

Canonical product URL: <https://bergscope.com>. Repository: <https://github.com/lakhyach/bergscope>. Use the synthetic benchmark only as a reproducible fixture result; do not present it as customer or production data.

## Release checks

- Confirm the current figure in [BENCHMARKS.md](BENCHMARKS.md): 15,007 simulated S3 object versions (including delete markers), 9,504 seeded leaks detected, 0 false positives, 0 false negatives, and **0.3695 s median reconciliation across five runs**.
- The CLI package name is `iceberg-ledger-inspector`; the command is `iceberg-ledger --demo`. Confirm its PyPI page exists before announcing installation.
- Confirm public reports and `/verify` work at <https://bergscope.com/reports/polaris> and <https://bergscope.com/verify>.
- Keep billing in its approved state and make no pricing or customer outcome claims beyond the live product’s actual terms.

## GitHub and PyPI

The repository is already `https://github.com/lakhyach/bergscope` on `main`. Check `git status --short`, ensure `.env.production` is ignored, commit only reviewed source/docs, then `git push origin main`. For the CLI release, configure PyPI Trusted Publishing for this repository, `.github/workflows/release-pypi.yml`, and the `pypi` environment. Create a version tag only after checking the package version and workflow configuration; then verify the GitHub Actions publish job and install the released package in a clean environment:

```sh
python -m pip install iceberg-ledger-inspector
iceberg-ledger --demo
```

## Live launch posts

Use the exact copy in [READY_TO_POST.md](READY_TO_POST.md). Verify the links and benchmark first. The 0.3695 s result is from the reproducible local MinIO fixture, not customer production data. Follow each community’s current self-promotion rules and avoid duplicate cross-posts or vote requests.

## Design-partner outreach

Use the five individually personalized templates in [READY_TO_POST.md](READY_TO_POST.md). Contact only people whose public work makes the outreach relevant; stop if they decline. Begin with a metadata-only bundle and agree on scope, retention, and deletion before accepting customer material.

## Search and measurement

Add `https://bergscope.com` as a domain property in Google Search Console and Bing Webmaster Tools; verify ownership through DNS, then submit `https://bergscope.com/sitemap.xml`. Create a dedicated GA4 property/data stream for Bergscope and set `NEXT_PUBLIC_GA_MEASUREMENT_ID` in the production environment. Do not reuse another product’s measurement ID. Monitor the first real visits and verify that the production tag fires before using analytics for decisions.
