# Commercial hosting notes

## Recommended pilot profile

Use one paid ARM64/x86-64 VM with Docker Compose, Caddy, the standalone Next.js image, the private FastAPI API, one Celery worker, and one Celery scheduler. Use managed PostgreSQL and Redis with TLS. Keep the API reachable only on the Compose network; the only public listeners are Caddy ports 80/443. Start with one worker and scale it after measuring queue depth and scan duration.

This is the lowest-complexity credible commercial configuration in this repository. It avoids serverless request-body ceilings for 32 MiB metadata ZIP uploads and keeps the stateful queue worker online. Cost is provider/region/traffic dependent; obtain the selected VM, database, Redis, egress, and backup quotes before launch.

## Provider choices

- **Paid VM + Caddy + Compose:** default for an early commercial pilot. The repository includes `compose.production.yml` and a Caddyfile that automatically obtains HTTPS certificates. The operator supplies DNS, host, backups, and monitoring.
- **Render:** the checked-in blueprint now uses paid services. Use it only after adding a web service for Next.js and validating signed upload/download behavior through the proxy. Render free instances are not a production option.
- **Fly.io:** usage-based and requires a real app name, machine sizing, volume/managed data plan, worker availability, and secrets. `fly.toml` is a template, not a deploy-ready account configuration.
- **Cloudflare:** Pages static export is not compatible with this server-rendered app and API flow. Cloudflare Workers can host Next.js through OpenNext/vinext adapters, but that is a separate deployment target requiring adapter and upload-limit validation. Do not point the current app at Pages as if it were a drop-in host.
- **Oracle Always Free:** may reduce pilot cost, but idle compute can be reclaimed. Use only with verified backups and a tested restore path; do not promise uptime based on the free allocation.
- **Vercel:** use only a plan eligible for commercial use. Hobby is restricted to personal, noncommercial projects.
- **Neon and Upstash:** use managed products with TLS and a plan that explicitly permits the expected commercial workload. A free development quota is not the production capacity plan.

## Rollout steps

1. Provision a VM, DNS record, Neon Postgres database, and Upstash Redis database. Permit only inbound TCP 80/443 (UDP 443 optional) and operator SSH; never expose PostgreSQL, Redis, or port 8000.
2. Create `.env.production` from `.env.example`; use a 32-byte cryptographically random Ed25519 private key encoded in base64. Inject live provider API keys, webhook secrets, and price IDs from the provider vault. Configure the webhook URL as `https://<domain>/api/billing/<provider>/webhook`.
3. Confirm managed PostgreSQL uses `sslmode=require` or stronger and Redis uses `rediss://`. Confirm `APP_ORIGIN` and `NEXT_PUBLIC_SITE_URL` match exactly and `SITE_ADDRESS` is the same DNS hostname.
4. Run `scripts/deploy-preflight.sh` or `scripts/deploy-preflight.ps1`; it does not print secret values. Resolve every failure before deployment.
5. Run `docker compose --env-file .env.production -f compose.production.yml up -d --build`; verify `https://<domain>/health` through the same-origin web proxy, sign in, run the sandbox, download and verify a report, and test a provider sandbox webhook in the provider's test environment before switching billing to live.
6. Confirm database backup and restore, signing-key recovery, queue recovery, and alert delivery before inviting a design partner. A managed database URL or deployment config alone does not establish those operational controls.

## Runtime boundaries

The app has one scheduler process; do not scale scheduler replicas. API and worker must share `DATABASE_URL`, `REDIS_URL`, and `REPORT_SIGNING_KEY`. The browser sees only the public site; `ENGINE_URL` remains the private service hostname. The public verification and sandbox counters are partitioned by client IP. The checked-in Caddy ingress overwrites `X-Forwarded-For`; if Cloudflare proxying or a different ingress is used, configure a trusted-proxy chain that replaces client-supplied forwarding headers before they reach Next.js. Retain access logs without request bodies or credentials, and set alerting on degraded `/health`, worker queue age, and failed scheduled scans.
