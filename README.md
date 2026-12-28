# Bergscope

**Read-only Apache Iceberg storage inspection and replayable deletion evidence.** Bergscope compares Iceberg metadata with an observed object-version inventory to help platform, data, security, and audit teams find storage candidates and review what a bounded capture can prove.

[Website](https://bergscope.com) · [Product](https://bergscope.com/product) · [Documentation](https://bergscope.com/docs) · [Pricing](https://bergscope.com/pricing) · [Synthetic sandbox](https://bergscope.com/#sandbox) · [Sample report](https://bergscope.com/reports/polaris) · [Public report verifier](https://bergscope.com/verify) · [Inspector CLI](cli/README.md)

> Bergscope reports observed evidence. It does not delete or restore customer objects, guarantee complete erasure, or replace the source platform’s retention controls.

## What Bergscope does

- Follows Iceberg metadata, manifests, data files, and delete files to build a scoped reachability view.
- Compares declared references with visible current and noncurrent S3-compatible object versions.
- Identifies candidate orphaned or retained objects and estimates storage cost from configured storage-class rates.
- Checks bounded deletion targets against the supplied baseline, reachable snapshots, and observed object versions.
- Produces canonical JSON reports and reviewable HTML/PDF workpapers with a SHA-256 fingerprint and Ed25519 signature.
- Supports offline bundle analysis through the Inspector CLI and recurring, scoped observations through workspace monitors.
- Groups recurring monitor findings into durable incidents with occurrence history, run-level traceability, acknowledgement, and resolution only after a complete successful observation clears the condition.

The public sandbox uses synthetic metadata and object versions. It requires no account or cloud credentials.

## Product views

These screenshots show the synthetic demonstration interface. The findings are sample data, not a measurement of a customer bucket. The workspace views below are captured separately using the public synthetic report.

| Workspace overview | Evidence runs | Catalog monitors |
| --- | --- | --- |
| ![Synthetic workspace overview](apps/web/public/product/workspace-overview.webp) | ![Evidence runs](apps/web/public/product/workspace-runs.webp) | ![Catalog monitors](apps/web/public/product/workspace-monitor.webp) |

| Reports | Alerts | Workspace settings |
| --- | --- | --- |
| ![Reports](apps/web/public/product/workspace-reports.webp) | ![Alerts](apps/web/public/product/workspace-alerts.webp) | ![Workspace settings](apps/web/public/product/workspace-settings.webp) |

| API keys | Team | Billing |
| --- | --- | --- |
| ![API keys](apps/web/public/product/workspace-keys.webp) | ![Team](apps/web/public/product/workspace-team.webp) | ![Billing](apps/web/public/product/workspace-billing.webp) |

| Storage findings | File-level lineage | Bounded deletion evidence |
| --- | --- | --- |
| ![Synthetic storage findings in Bergscope](apps/web/public/product/storage-scan.png) | ![Synthetic file lineage in Bergscope](apps/web/public/product/catalog-lineage.png) | ![Synthetic deletion workpaper in Bergscope](apps/web/public/product/deletion-proof.png) |

## How an inspection works

```mermaid
flowchart LR
  A[Iceberg metadata and manifests] --> G[Reachability graph]
  B[Scoped object-version listing] --> R[Observed inventory]
  G --> C[Reconcile references and versions]
  R --> C
  C --> D[Findings and coverage limits]
  D --> E[Signed JSON report]
  D --> F[HTML and PDF workpaper]
  E --> V[Public verifier or offline CLI]
```

The result is bounded by the metadata, catalog scope, permissions, object inventory, and capture time provided. A missing permission or incomplete inventory can make a conclusion inconclusive; it is not treated as proof that an object is absent.

## System architecture

```mermaid
flowchart TB
  U[Engineer or reviewer] --> W[Next.js web app]
  U --> CLI[Inspector CLI]
  W -->|same-origin API and event stream| API[FastAPI service]
  API --> DB[(PostgreSQL)]
  API -->|queue jobs| REDIS[(Redis)]
  REDIS --> WORKER[Celery worker]
  SCHED[Celery scheduler] --> REDIS
  WORKER --> DB
  WORKER --> ICE[Iceberg metadata and manifests]
  WORKER --> OBJ[S3-compatible version inventory]
  WORKER --> SIGN[Ed25519 report signer]
  CLI -->|read-only capture or offline bundle| ICE
  CLI -->|read-only capture| OBJ
  CLI -->|metadata bundle upload| API
  API --> REPORT[Report and evidence endpoints]
```

The API, worker, and scheduler share the database, Redis broker, and signing configuration. The scheduler is a single-instance process. In production, PostgreSQL and Redis are expected to be externally managed TLS services; their ports are not published by the production Compose file. The web container reaches the API over the private Compose network.

## Try the synthetic sandbox

Open [bergscope.com](https://bergscope.com) and choose a scenario:

1. **Silent purge** — a catalog operation appears successful while objects remain visible.
2. **Versioning trap** — a delete marker hides an older object version that still consumes storage.
3. **Clean deletion** — the targeted file is absent within the complete synthetic observation scope.

Run the scan, review findings, lineage, and deletion checks, then download a report. These scenarios use generated fixtures and do not connect to a live catalog or bucket.

## Run locally

### Requirements

- Docker Engine with the Compose plugin
- Git, if cloning the repository
- Python 3.11+ and Node.js are needed only for the language-specific development workflows below

### Start the full local stack

From the repository root:

```sh
docker compose up --build --wait
```

The Compose stack starts the Next.js web app, FastAPI API, Celery worker and scheduler, PostgreSQL, Redis, and a local MinIO object store. Local database, Redis, and MinIO ports bind to loopback only. The MinIO console and credentials in the local Compose file are for development; never reuse them in a public deployment.

| Service | Local URL |
| --- | --- |
| Web app and sandbox | [http://localhost:3000](http://localhost:3000) |
| API health and metrics | [http://localhost:58000/health](http://localhost:58000/health), [http://localhost:58000/metrics](http://localhost:58000/metrics) |
| API development schema | [http://localhost:58000/docs](http://localhost:58000/docs) |
| MinIO S3 endpoint | [http://localhost:59000](http://localhost:59000) |
| MinIO console | [http://localhost:59001](http://localhost:59001) |
| PostgreSQL | `localhost:55432` |
| Redis | `localhost:56379` |

Use `docker compose ps` to view service health and `docker compose logs -f web api worker scheduler` to follow application logs. Stop the stack with `docker compose down`; named volumes retain local state. Add `-v` only when you intentionally want to delete the local database, queue, and object-store data.

## Inspector CLI

The CLI is a read-only companion for offline inspection, scoped captures, and customer-run workspace submissions. When hosted AWS identity is unavailable, `iceberg-ledger submit` captures with the customer's local AWS credentials, uploads a metadata-only bundle, and saves the verified signed report. AWS credentials remain with the customer; the bundle and report remain sensitive evidence. See the complete [CLI guide](cli/README.md) for setup, permissions, data handling, and limitations.

Install from the repository root:

```sh
python -m pip install .
iceberg-ledger --demo
```

Analyze a fixture offline and verify a signed report:

```sh
iceberg-ledger sample versioning --out retention.zip
iceberg-ledger audit retention.zip --out findings.json
iceberg-ledger verify findings.json --trusted-key BASE64_PUBLIC_KEY
iceberg-ledger triage findings.json --trusted-key BASE64_PUBLIC_KEY > review-queue.csv
iceberg-ledger verify review.json --require-signed-review --trusted-key BASE64_PUBLIC_KEY
iceberg-ledger replay findings.json retention.zip
```

Capture a scoped Iceberg table from an AWS credential profile:

```sh
iceberg-ledger capture --bucket example-lake --prefix warehouse/events \
  --metadata s3://example-lake/warehouse/events/metadata/current.metadata.json \
  --baseline s3://example-lake/warehouse/events/metadata/baseline.metadata.json \
  --targets targets.txt --attest-complete --out capture.zip
iceberg-ledger audit capture.zip --out findings.json
```

Live capture requires read access to the scoped bucket and metadata, manifests, and object versions. Glue catalog enumeration is optional and requires the corresponding read permissions. Review metadata bundles under your data-handling policy: they do not contain table rows, but metadata can include object names, partition values, and file statistics. Use `iceberg-ledger capture --help` for current options. Do not assert complete scope unless every active table that may own the prefix has been accounted for.

## Evidence and report interpretation

| Result | Meaning |
| --- | --- |
| **Retained / Leaked** | A reachable snapshot reference or surviving object version was observed within the captured scope. |
| **Verified Purged** | A target was in the supplied baseline, absent from all observed retained snapshots, and absent from a complete object-version listing at the reported checkpoint. This is limited to that scope and observation. |
| **Inconclusive** | Required lineage, permissions, inventory, lifecycle context, or another coverage condition was missing or uncertain. Do not treat it as proof of absence. |

Cost is an estimate based on visible object sizes and configured rates. The estimate is not a cloud bill and may exclude minimum-duration charges, archival overhead, request costs, taxes, and provider-specific billing rules. Referenced objects and candidates with incomplete evidence are not presented as confirmed savings.

Live S3 reports can also carry a signed snapshot of bucket versioning, lifecycle configuration status and sanitized overlapping schedules, plus bucket-level Object Lock status. When capture coverage is complete and stable, a deterministic sample of up to 5,000 object versions can show overlap with simple prefix-only age thresholds. This sample does not establish lifecycle eligibility or completed provider processing. Conditional tag/size rules, per-version retention and legal holds are not evaluated; lifecycle settings are read after inventory capture and are not an atomic snapshot. Offline bundles do not contain provider configuration, so their reports identify that context as not recorded.

Ed25519 signatures let a reviewer verify that a report matches its signing key and canonical payload. Signature verification does not establish that the input inventory was complete, that the source operator’s assertions were true, or that the report came from an independently trusted timestamp authority. An optional RFC 3161 token can be checked when supplied with a separately trusted certificate chain.

## Plans and usage limits

The current plan limits are enforced by the service and shown on the [pricing page](https://bergscope.com/pricing):

| Plan | Evidence runs / month | Iceberg tables / capture | Scheduled monitors / workspace |
| --- | ---: | ---: | ---: |
| Design Partner | 10 | 25 | 2 |
| Platform | 30 | 100 | 10 |
| Enterprise | 150 | 500 | 50 |

Runs count when a scan is accepted into the queue. Capture limits count distinct non-baseline Iceberg tables. Monitor intervals can be configured from 1 to 168 hours, subject to each plan’s monitor allowance. The Design Partner plan is restricted to one agreed S3 bucket prefix after a scan or monitor binds the workspace scope. Plan prices, taxes, payment terms, and any enterprise support scope are defined at checkout and on the pricing page; no response-time SLA is implied here.

## Self-hosting and production

The production Compose file runs the web app, private API, worker, and single scheduler. It expects:

- A public HTTPS origin and a configured reverse proxy on the external Docker network named `proxy` (the checked-in production labels target Traefik’s `websecure` entrypoint and `le` certificate resolver).
- A TLS-enabled PostgreSQL connection and TLS-enabled Redis connection.
- A persistent Ed25519 report-signing key. Preserve it securely across deployments and backups; replacing it affects verification of reports signed by that key.
- Live billing credentials, webhook signing secret, and product IDs when enabling paid plans.
- GitHub OAuth credentials and the registered callback `https://<your-domain>/api/auth/github/callback` when enabling GitHub sign-in.

Create a private production environment file from the example and fill values in a secret manager or secure deployment interface:

```powershell
Copy-Item .env.example .env.production
# Set the required values without committing the file.
./scripts/deploy-preflight.ps1
docker compose --env-file .env.production -f compose.production.yml up -d --build
```

On Bash, use `sh scripts/deploy-preflight.sh` in place of the PowerShell preflight. The preflight requires canonical HTTPS origins, TLS database and queue URLs, a valid signing key, a live billing configuration, and paired OAuth credentials when OAuth is set. Keep `.env.production` private; environment files and secret keys are excluded by `.gitignore`.

For the operational checklist, backups, recovery, and provider trade-offs, see [commercial hosting notes](infra/HOSTING.md) and [solo operations](SOLO_OPS.md). A configuration file alone does not prove a backup restore, service-level objective, or disaster-recovery plan.

## Development

### Python API and worker

```sh
python -m pip install -e '.[server,dev]'
ruff check services tests benchmarks launch-automation
pytest -q
```

### Web application

```sh
npm --prefix apps/web ci
npm --prefix apps/web run lint
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
```

For browser end-to-end coverage, install Playwright Chromium in `apps/web` and run `npm run test:e2e`. Full-stack tests use the local Compose dependencies; see `.github/workflows/ci.yml` for the CI sequence. Run the instrumented performance benchmark with `python benchmarks/run.py`; publish results only after a successful, reproducible run and record the environment in [BENCHMARKS.md](BENCHMARKS.md).

## Repository map

| Path | Contents |
| --- | --- |
| `apps/web/` | Next.js site, workspace UI, public tools, and browser tests |
| `services/iceberg_ledger/` | FastAPI service, Iceberg analysis, billing, jobs, and SQL migrations |
| `cli/` | Inspector CLI documentation and packaging entry point |
| `tests/` | Python API, worker, billing, security, and analysis tests |
| `infra/` | Local infrastructure setup and hosting guidance |
| `scripts/` | Deployment preflight and operational scripts |
| `apps/web/app/docs/` | Versioned product and integration documentation served by the website |
| `growth/`, `marketing/` | Launch and marketing materials; not runtime dependencies |

## Security and responsible use

- Use least-privilege read access scoped to the target bucket and metadata paths.
- Do not paste production credentials, customer object names, or sensitive metadata into public issues.
- Treat uploaded metadata bundles and signed reports according to your organization’s data-handling policy.
- Do not use an incomplete or inconclusive capture to claim deletion, compliance, or guaranteed savings.
- Report suspected security issues privately to [hello@bergscope.com](mailto:hello@bergscope.com) rather than posting exploit details publicly.

## License

The Inspector CLI and repository are distributed under the [Apache License 2.0](LICENSE). Bergscope is independent and is not affiliated with or endorsed by the Apache Software Foundation.
