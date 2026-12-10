# Bergscope

Bergscope reconciles Apache Iceberg manifests against S3-compatible object versions. It identifies orphan candidates, estimates their recurring storage charge, checks bounded deletion targets, and exports a signed audit workpaper.

## Local setup

Install Docker with Compose. From the repository root run:

```sh
docker compose up --build --wait
```

| Surface | Local address |
| --- | --- |
| Web and ungated sandbox | http://localhost:3000 |
| FastAPI health, metrics and development API docs | http://localhost:58000/health, /metrics, /docs |
| MinIO S3 API and console | http://localhost:59000 and http://localhost:59001 |
| Postgres and Redis | ports 55432 and 56379 on loopback |

The first build compiles the pinned upstream MinIO community source because the former public images were removed. It also downloads Python and Node dependencies. The object-store console uses the local-only credentials shown in Compose. PostgreSQL runs application queries as the non-superuser `ledger` role. Local persistence lives in named volumes.

Open the sandbox and run Silent purge, Versioning trap, and Clean deletion. Choose a report tab to inspect evidence and download JSON, HTML, PDF or the metadata ZIP. No account or live cloud access is required for these three fixtures. Create a workspace to exercise the separately queued upload path. Download a fixture and upload it from the new workspace. The fixture contains Iceberg JSON and real Avro object containers with synthetic object sizes.

## Architecture

```mermaid
flowchart LR
  V[Visitor or data engineer] --> W[Next.js App Router]
  V --> C[Read-only Inspector CLI]
  W -->|Same-origin API proxy and SSE| A[FastAPI]
  A -->|Tenant-scoped transaction| P[(PostgreSQL)]
  A -->|Job ID only| R[(Redis broker)]
  R --> Q[Celery workers]
  B[Celery beat recovery and schedules] --> R
  Q --> P
  Q --> E[Iceberg graph and version reconciliation]
  E --> S[Ed25519 evidence signer]
  Q -->|List versions and read metadata| I[S3 or MinIO]
  Q -->|List declared namespaces| G[AWS Glue]
  C -->|Read-only acquisition| I
  C -->|Metadata ZIP| A
  A -->|Public JSON verification and digest lookup| F[Auditor]
```

## Meaning of a result

- **Verified Purged** means a declared target was in the supplied baseline, absent from all observed retained snapshots, and absent from the listed object versions. Graph, ownership, inventory, and the capture checkpoint must be complete. Reports cannot establish erasure from unobserved catalogs, copies, backups or subjects.
- **Retained / Leaked** means a retained snapshot reference or an actual surviving object version was observed. A delete marker alone does not establish object erasure.
- **Inconclusive (Permission / Lifecycle Pending)** means some evidence, target lineage or lifecycle information was missing. Retake a controlled capture with explicit ownership and read access.
- Cost uses your per-storage-class monthly rates and configured billing unit. The default is GiB (2³⁰ bytes), the unit AWS calls GB for billing. The report also provides decimal GB and exact bytes. Referenced paths, very recent candidates and scopes with incomplete evidence stay out of recovery estimates. Pricing defaults to $0.023 for STANDARD as an example, with the 128 KiB size floor for applicable classes. Unpriced eligible bytes are reported separately. Minimum-duration charges, archival overhead, API fees, and actual cloud bills are outside the estimate. [AWS S3 pricing units](https://aws.amazon.com/s3/pricing/)

A signed report commits to the canonical JSON payload and issuance timestamp using SHA-256 and Ed25519. An external reviewer can verify the signature offline and compare the key with a separately trusted public key. A published receipt records when this installation first observed the fingerprint and exposes no report contents. It is a Ledger receipt, not an independent timestamp authority. An offline inventory is an assertion from the source operator. Signing proves the analyzer's statement about that input.

For independent timestamp verification, configure `RFC3161_TRUSTED_CA_PEM` with the approved TSA chain and attach a DER `.tsr` issued for the report fingerprint on `/verify`. The verifier uses OpenSSL to check the signed token and message imprint. The application does not contact a timestamp provider.

## Inspector CLI

```sh
pip install .
iceberg-ledger sample polaris --out sample.zip
iceberg-ledger audit sample.zip --out result.json
iceberg-ledger capture --bucket your-bucket --prefix lake/events \
  --metadata s3://your-bucket/lake/events/metadata/current.metadata.json \
  --baseline s3://your-bucket/lake/events/metadata/baseline.metadata.json \
  --targets targets.txt --attest-complete --out capture.zip
```

Use `--catalog 123456789012 --namespace warehouse` for Glue, or `--endpoint http://localhost:59000` for a local S3-compatible store. Scope attestation should only be supplied once every active table owning the prefix has been accounted for. For a baseline partition or window, pass `--select` with JSON such as `{"partition":{"day":"2026-10-01"}}` or `{"day_field":"day","before":"2026-11-01"}`. Treat a transform encoded as integer days only as an Iceberg day partition. See [the CLI guide](cli/README.md) for replay details and offline verification.

## Production deployment

The production Compose profile is designed for a small commercial pilot on a paid VM. It runs the Next.js site, private FastAPI API, separate Celery worker and scheduler, and Caddy HTTPS ingress. PostgreSQL and Redis are external managed services, so production uses TLS connections and does not expose database, queue, or engine ports publicly. See [commercial hosting notes](infra/HOSTING.md).

```powershell
Copy-Item .env.example .env.production
# Edit .env.production with your real domain, TLS contact, TLS database/Redis URLs,
# a persistent random signing key, and live billing provider credentials.
./scripts/deploy-preflight.ps1
$envFile = (Resolve-Path .env.production).Path
docker compose --env-file .env.production -f compose.production.yml up -d --build
```

On Bash, copy `.env.example` to `.env.production`, edit it, run `sh scripts/deploy-preflight.sh`, then run `docker compose --env-file .env.production -f compose.production.yml up -d --build`. Point the domain's DNS A/AAAA records at the VM and permit inbound TCP 80/443 (and UDP 443 for HTTP/3). Caddy obtains and renews public TLS certificates automatically. Keep the API and worker images on the same release and signing key. Back up Caddy state, PostgreSQL through the managed provider, and the signing key in a separate secret manager.

The existing Render blueprint now uses paid instances; Render's free tier is for previews and tests, not a production SaaS. Fly.io is usage-priced and the checked-in `fly.toml` remains a template until you set the app name, secrets, persistent worker sizing, and scaling. Vercel configuration is for eligible paid commercial plans only; Hobby is personal/noncommercial. Cloudflare Pages is suitable for a static export, not this server-rendered Next.js app. A Cloudflare Workers migration needs the Next adapter path (OpenNext or vinext) and must pass the full-stack tests before it replaces the Compose deployment. An Oracle Always Free VM can be an opportunistic pilot host, but it may be reclaimed when idle and should not be treated as an availability commitment.

The preflight scripts validate canonical HTTPS and same-origin CORS, TLS PostgreSQL and Redis URLs, signing-key format and entropy, OAuth secret pairing, certificate domain, and the chosen live billing configuration. Do not run production with sandbox billing credentials. See [solo operations](SOLO_OPS.md), [trust](growth/TRUST.md), and [launch staging](launch-automation/README.md).

## Development and testing

```sh
pip install -e '.[server,dev]'
ruff check services tests benchmarks launch-automation
pytest -q
python -m build
npm --prefix apps/web ci
npm --prefix apps/web run lint
npm --prefix apps/web run typecheck
npm --prefix apps/web run build
cd apps/web
npx playwright install chromium
npm run test:e2e
```

Run the instrumented MinIO benchmark from the repository root with `python benchmarks/run.py`. Published numbers belong in [BENCHMARKS.md](BENCHMARKS.md) only after a successful run. See [decisions](DECISIONS.md) and [the approved validation brief](IDEA_BRIEF_V2.md).
