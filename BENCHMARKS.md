# Reproducible reconciliation benchmark

Measured 2026-12-10 15:15 UTC on Windows  · Python 3.11.15.
Loopback MinIO S3 API, versioning enabled. Real Iceberg-format Avro metadata, small placeholder object bodies, and independently seeded expected leaks. Timing excludes application UI, PDF export, and cross-region latency.

| Metric | Measured |
| --- | ---: |
| Object keys seeded | 14,507 |
| Inventory versions including markers | 15,007 |
| Intentional noncurrent-version cases | 500 |
| Known physically absent proof targets | 500 |
| True positive / false positive / false negative leaks | 9,504 / 0 / 0 |
| Recoverable bytes, exact fixture ground truth | 3,167,636 |
| Seed time | 22.867 s |
| Live metadata and inventory capture time | 3.361 s |
| Reconciliation median, 5 runs | 0.3695 s |
| Version rows per second, median | 40,619 |
| Python allocation peak, separate measured run | 39.49 MiB |
| Process RSS after scan | 153.48 MiB |

Run again with `python benchmarks/run.py` against the local Compose MinIO service.
The seeded bucket is unique to the benchmark and is removed using its captured version IDs afterwards.
