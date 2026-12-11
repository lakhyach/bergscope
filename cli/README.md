# Bergscope Inspector CLI

Project: [bergscope.com](https://bergscope.com) · [GitHub](https://github.com/lakhyach/bergscope) · [Sample signed report](https://bergscope.com/reports/polaris) · [Report verifier](https://bergscope.com/verify)

Read-only inspection for Apache Iceberg storage. The CLI follows metadata references, compares the resulting file graph with an S3-compatible object-version inventory, and emits replayable findings. It never reads table-row contents or deletes objects.

## Try it in seconds

Requires Python 3.11+. No AWS credentials, catalog, account, or network access are needed for the synthetic demo.

```console
$ python -m pip install iceberg-ledger-inspector
$ iceberg-ledger --demo
{
  "scenario": "polaris",
  "verdict": "Retained / Leaked",
  "wastedBytes": 96000001042,
  "coverageIssues": 0,
  "fingerprint": "not-signed-in-local-demo"
}
```

The PyPI project name was available when checked for this release preparation; package names can be claimed by another publisher before upload. The demo uses synthetic metadata and is deterministic except for optional local signing configuration.

## Offline evidence bundles

```console
iceberg-ledger sample versioning --out retention.zip
iceberg-ledger audit retention.zip --out findings.json
iceberg-ledger verify downloaded-signed-report.json
iceberg-ledger replay downloaded-signed-report.json retention.zip
```

`sample` supports `polaris`, `versioning`, and `clean`. `audit` analyzes an uploaded metadata-only bundle offline. `verify` checks the report fingerprint and Ed25519 signature; pass `--trusted-key BASE64_PUBLIC_KEY` to require a specific issuer. `replay` additionally reproduces the finding from its original bundle.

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

The bundle contains metadata, manifests, and object inventory—not table-row files. Metadata can still contain object names, partition values, and file statistics, so review the bundle under your normal data-handling policy. Live capture does not modify catalogs, buckets, or objects. Exit codes `3` and `4` indicate observed leaks and incomplete evidence when the corresponding `--fail-on` mode is enabled.

## Build from source

```console
python -m pip install '.[dev]'
iceberg-ledger --demo clean
```

This CLI uses the same scanner as the Bergscope service. Apache-2.0 licensed.
