# Bergscope founder launch day

This sequence publishes the current code and CLI, deploys the commercial pilot, then begins public launch and design-partner discovery. Budget 2–4 focused hours plus provider setup time. Real GitHub, PyPI, DNS, host, billing, and outreach accounts are required; this document prepares the steps but does not publish or contact anyone for you.

## 0. Confirm release inputs

- Confirm the benchmark result in [BENCHMARKS.md](BENCHMARKS.md). The latest rerun measured **15,007 S3 object versions (including delete markers), 9,504 true-positive leaks, zero false positives, zero false negatives, and 0.3695 s median reconciliation across five runs**. The earlier run on 2026-12-09 measured 0.5189 s; use the refreshed figure in launch posts. The scan used a local loopback MinIO fixture with small placeholder object bodies; do not describe these as production customer results.
- Choose the GitHub organization/repository URL, production domain, VM, managed Postgres/Redis plans, billing provider, and support inbox. These are deliberately not fabricated in the repository.
- Review package contents and the Apache-2.0 license. Check the PyPI project name one final time; the name was unclaimed when checked on 2026-12-10, but that can change.

## 1. Push the repository and publish the CLI

From the project root, first create the GitHub repository in your organization and use its actual URL in place of the placeholder:

```powershell
git init
git add .
git status --short
git commit -m "Prepare Bergscope launch"
git branch -M main
git remote add origin <YOUR_GITHUB_REPOSITORY_URL>
git push -u origin main
```

Before `git add`, confirm `.env.production`, local `.env`, report bundles, and credentials are not staged. The workspace provided for this pass has no `.git` directory, so there is no existing history or remote to push.

Configure PyPI Trusted Publishing for the repository, workflow `.github/workflows/release-pypi.yml`, and environment `pypi`. Then create the release; the GitHub Actions workflow builds the sdist/wheel and publishes with OIDC, without a long-lived PyPI token:

```powershell
git tag -a v0.1.0 -m "Bergscope Inspector 0.1.0"
git push origin v0.1.0
gh release create v0.1.0 --title "Bergscope Inspector 0.1.0" --notes "Read-only Iceberg storage and retention evidence CLI."
```

Wait for the release workflow to pass, then verify `python -m pip install iceberg-ledger-inspector` and `iceberg-ledger --demo` from a clean virtual environment. If the PyPI name was claimed in the meantime, change `project.name`, the workflow environment URL, README install command, and this checklist before tagging.

## 2. Deploy the live commercial app

Provision a paid small VM, DNS, TLS-enabled managed Postgres, TLS Redis, and billing products. The lowest-operations path is paid VM + Docker Compose + Caddy; see [hosting notes](infra/HOSTING.md). Do not use Vercel Hobby or Render Free for the commercial service.

```powershell
Copy-Item .env.example .env.production
# Edit .env.production in a local secret-safe editor. Set all provider values;
# never paste production credentials into chat, source control, or launch posts.
./scripts/deploy-preflight.ps1
$envFile = (Resolve-Path .env.production).Path
docker compose --env-file .env.production -f compose.production.yml up -d --build
docker compose --env-file .env.production -f compose.production.yml ps
```

Set DNS A/AAAA records and allow inbound 80/443. Confirm Caddy issued a certificate and `https://<your-domain>/health` returns ready. Before inviting customers, complete this smoke sequence in the deployed browser: run all three sandbox cases, download JSON/HTML/PDF, upload the JSON at `/verify`, upload a metadata-only ZIP into a new workspace, create and revoke a test API key, and complete a billing-provider **test-mode** checkout/webhook. Only switch the provider to live after its tax, invoice, refund, and support settings are complete.

## 3. Publish the technical launch posts

Post only after the live links work and the benchmark still matches `BENCHMARKS.md`. Include the fixture details and make the evidence reproducible; do not imply production adoption or customer savings.

**Show HN title:** `Show HN: Bergscope – read-only Iceberg storage leak and deletion evidence inspector`

**Show HN body:**

> Iceberg metadata tells you which files a table references, while object storage can retain orphaned current and noncurrent versions after deletes, snapshot expiration, or failed purges. I built Bergscope Inspector to reconstruct the metadata graph, reconcile it with an S3-compatible version inventory, and export replayable signed findings without reading table rows or deleting objects.
>
> In the reproducible local MinIO benchmark, one fixture contained 15,007 object versions including delete markers. The scanner caught 9,504 seeded leaks with 0 false positives and 0 false negatives; median reconciliation was 0.3695 seconds over five runs (0.37 s rounded). These are fixture measurements, not customer production results. Benchmark setup and limitations: <link to BENCHMARKS.md>. Try the credential-free CLI demo with `pip install iceberg-ledger-inspector && iceberg-ledger --demo`.
>
> I’m looking for a few Iceberg platform teams to review a metadata-only storage recovery audit and tell me where the evidence model is incomplete. Feedback on the scope and false-positive boundaries is especially useful.

For `r/dataengineering`, use a shorter, discussion-first title such as **“I built a read-only Iceberg/S3 leak inspector—looking for feedback on the reconciliation model”**. Link the benchmark and CLI, state that the dataset is synthetic, and follow the community’s current self-promotion and project-posting rules. Do not cross-post identical copy or ask for votes.

## 4. Contact the first 10 design partners

Build a list of ten data platform leads, Iceberg/S3 operators, or privacy/retention owners with a clear work-related reason for each contact. Send individually through a legitimate business channel; personalize the opening line, avoid bulk automation, and stop if someone declines.

**Message template**

> Subject: Iceberg object-version audit for `<team/company>`
>
> Hi `<name>` — I saw `<specific public signal about their Iceberg/S3/retention work>`. I’m building Bergscope, a read-only inspector that follows Iceberg metadata references and checks whether orphaned or noncurrent S3 object versions remain after cleanup.
>
> We can start from a metadata-only ZIP and version inventory, so there’s no row data or production IAM connection in the first review. Would a 25-minute walkthrough of one bounded prefix be useful? I’m looking for feedback on coverage gaps and evidence quality, not asking you to change your lakehouse setup.
>
> `<your name>`

Track sent date, source signal, response, pain severity, current workaround, estimated annual storage or audit hours, and next step in a private CRM or spreadsheet. Do not claim that the benchmark's synthetic savings are their savings. Ask permission before retaining any customer-provided bundle and delete it on the agreed schedule.

## Launch-day stop conditions

- Any failed preflight item, TLS error, broken signature verification, cross-workspace access, upload rejection bug, stuck queue, or unexplained benchmark drift: pause public launch and fix it.
- Any missing billing webhook, tax/invoice setting, backup restore test, or signing-key recovery: keep checkout in test mode and do not onboard production evidence.
- Do not publish user data, live credentials, private bucket names, or customer benchmark results without written approval.
