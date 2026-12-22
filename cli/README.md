# Bergscope Inspector CLI

Project: [bergscope.com](https://bergscope.com) · [GitHub](https://github.com/lakhyach/bergscope) · [Sample signed report](https://bergscope.com/reports/polaris) · [Report verifier](https://bergscope.com/verify)

Read-only inspection for Apache Iceberg storage. The CLI follows metadata references, compares the resulting file graph with an S3-compatible object-version inventory, and emits replayable findings. It never reads table-row contents or deletes objects.

## Try it in seconds

Requires Python 3.11+. No AWS credentials, catalog, account, or network access are needed for the synthetic demo.

```console
$ python -m pip install "git+https://github.com/lakhyach/bergscope.git"
$ iceberg-ledger --demo
{
  "scenario": "polaris",
  "verdict": "Retained / Leaked",
  "wastedBytes": 96000001042,
  "coverageIssues": 0,
  "fingerprint": "not-signed-in-local-demo"
}
```

The CLI is not currently published on PyPI; the command above installs the package from the Bergscope source repository. The demo uses synthetic metadata and is deterministic except for optional local signing configuration.

## Offline evidence bundles

```console
iceberg-ledger sample versioning --out retention.zip
iceberg-ledger audit retention.zip --out findings.json
iceberg-ledger verify downloaded-signed-report.json
iceberg-ledger replay downloaded-signed-report.json retention.zip
```

`sample` supports `polaris`, `versioning`, and `clean`. `audit` analyzes an uploaded metadata-only bundle offline. `verify` checks the report fingerprint and Ed25519 signature; it also accepts a downloaded review packet and checks that the case and event records reference the signed report. Pass `--trusted-key BASE64_PUBLIC_KEY` to require a specific issuer. Version 1.1 packets also sign the exported review history. Use --require-signed-review to reject older unsigned histories and --trusted-key to pin both issuer keys. `replay` reproduces a report from its original bundle.

Compare signed reports using the issuer public key obtained through a trusted channel.

```console
iceberg-ledger compare before.json after.json --trusted-key BASE64_ED25519_PUBLIC_KEY
iceberg-ledger compare before.json after.json --trusted-key BASE64_ED25519_PUBLIC_KEY --format proof-csv
iceberg-ledger compare before.json after.json --trusted-key BASE64_ED25519_PUBLIC_KEY --format findings-csv
iceberg-ledger compare before.json after.json --trusted-key BASE64_ED25519_PUBLIC_KEY --format class-csv
iceberg-ledger compare before.json after.json --trusted-key BASE64_ED25519_PUBLIC_KEY --format policy-csv
iceberg-ledger compare before.json after.json --trusted-key BASE64_ED25519_PUBLIC_KEY --format lineage-csv
```

Comparison requires matching scope, source, engine and settings, and complete coverage. Cost changes are omitted when either report lacks storage rates. Changes describe observations and do not establish realized savings or deletion.
CSV output includes all changes and both report fingerprints. Redirect it to a file for review. Lineage export requires lineage recorded in both captures.
For JSON, use `--offset` and `--limit` to page through each change list.

## Read-only live capture

Use a local AWS profile or short-lived role credentials. The minimum permissions are `s3:ListBucket`, `s3:ListBucketVersions`, `s3:GetBucketVersioning`, `s3:GetObject`, and `s3:GetObjectVersion` for the scoped bucket and metadata prefix. Add Glue read permissions only when using `--catalog` and `--namespace`.

```console
iceberg-ledger capture --bucket example-lake --prefix warehouse/events \
  --metadata s3://example-lake/warehouse/events/metadata/current.metadata.json \
  --baseline s3://example-lake/warehouse/events/metadata/baseline.metadata.json \
  --targets targets.txt --attest-complete --out capture.zip
iceberg-ledger audit capture.zip --out findings.json
```

For Glue, add `--catalog 123456789012 --namespace warehouse`. For MinIO, add `--endpoint https://minio.example` and use credentials from the normal AWS environment/profile chain. Run `iceberg-ledger capture --help` for the complete option set.

## Submit from your own AWS environment

Hosted AWS scans require Bergscope to have a separately configured AWS caller identity. If that is unavailable, run the capture where your AWS profile or short-lived credentials already work, then let Bergscope analyze and sign the uploaded bundle. AWS credentials stay on the machine or CI runner doing the capture; the uploaded metadata bundle is still sensitive and is stored with the workspace until an administrator deletes the run. One accepted submission uses one run from the workspace's monthly allowance.

Create a workspace API key with only `scans:create` and `scans:read`, then provide it through the environment rather than a command-line argument. Use an explicit output path so a repeated job does not silently replace a previous report:

```console
read -s -p "Bergscope API key: " BERGSCOPE_API_KEY
export BERGSCOPE_API_KEY
iceberg-ledger submit \
  --workspace 00000000-0000-0000-0000-000000000000 \
  --bucket example-lake --prefix warehouse/events \
  --catalog 123456789012 --namespace analytics \
  --region us-east-1 --wait-seconds 300 \
  --trusted-key BASE64_ED25519_PUBLIC_KEY \
  --out reports/iceberg-review.json
```

The CLI captures with the local AWS credential chain, uploads one ZIP bundle, waits for the workspace run, verifies the returned report's fingerprint and Ed25519 signature, and writes the signed JSON report only after verification succeeds. `--profile` selects a local AWS profile; `--api-url` targets a self-hosted Bergscope API. Use HTTPS for remote API URLs. If the wait expires or the network drops after upload, check workspace run history before submitting again because the accepted run may still be processing. The bundle and report can contain object paths and metadata; protect them like other customer evidence. Use `--force` only when you intend to replace an existing output file.

Replace `BASE64_ED25519_PUBLIC_KEY` with the issuer key obtained through a trusted channel. The optional `--trusted-key` pins the expected issuer. Without it, signature verification establishes integrity with the key embedded in the report, which alone does not establish the issuer's identity.

For scheduled CI, use an expiring workspace key stored in the CI secret manager, a narrowly scoped AWS role, and a unique report path per run. Review the scope and report coverage; this workflow does not make incomplete inventory conclusive and does not change customer storage.

The bundle contains metadata, manifests, and object inventory—not table-row files. Metadata can still contain object names, partition values, and file statistics, so review the bundle under your normal data-handling policy. Live capture does not modify catalogs, buckets, or objects. Exit codes `3` and `4` indicate observed leaks and incomplete evidence when the corresponding `--fail-on` mode is enabled.

## Build from source

```console
python -m pip install '.[dev]'
iceberg-ledger --demo clean
```

This CLI uses the same scanner as the Bergscope service. Apache-2.0 licensed.

# Resume an accepted workspace run

If the submission times out after acceptance, use the run UUID from the CLI or workspace history:

```sh
iceberg-ledger fetch --workspace WORKSPACE_UUID --run RUN_UUID --out report.json --trusted-key BASE64_PUBLIC_KEY
```

Set `BERGSCOPE_API_KEY` to a key with `scans:read`. This command only reads the existing run, verifies its signature and saves the report. It does not upload a bundle or consume another run. Use `--force` only to replace an existing output file. Without `--trusted-key`, signature validity is checked without pinning the issuer.

`submit` retries an interrupted upload once with the same request key and bundle. If both responses fail, check workspace history before starting a new submission. A new CLI invocation uses a new key.

To customize signed analysis assumptions, pass `--options analysis.json` to `submit`. For example, `{"rates":{"STANDARD":"0.023","STANDARD_IA":"0.0125"},"rate_unit":"GiB","minimum_age_hours":72,"lifecycle_pending":false}`. Rates are USD per selected unit per month. The server validates and records the options; omitted storage classes remain unpriced.
