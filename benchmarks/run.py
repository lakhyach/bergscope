"""Run a locally seeded, ground-truth reconciliation benchmark."""
import argparse
import os
import platform
import statistics
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import boto3
import psutil
from iceberg_ledger.bundle import Root, read_bundle
from iceberg_ledger.connectors import capture_bundle
from iceberg_ledger.demo import SCOPE, URI, fixture
from iceberg_ledger.engine import RETAINED, VERIFIED, analyze
from iceberg_ledger.model import AnalysisOptions, Scope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:59000")
    parser.add_argument("--scale", default=5000, type=int)
    parser.add_argument("--repeats", default=5, type=int)
    parser.add_argument("--out", type=Path, default=Path("BENCHMARKS.md"))
    args = parser.parse_args()
    if urlsplit(args.endpoint).hostname not in {"localhost", "127.0.0.1", "minio"}:
        parser.error("Benchmark writes only to the local object store")
    if args.scale < 2 or args.repeats < 2:
        parser.error("Use at least two files per class and two repetitions")
    bucket = "ledger-benchmark-" + uuid4().hex[:12]
    scope = Scope(bucket=bucket, prefix=SCOPE.prefix)
    target_uri = f"s3://{bucket}/{scope.prefix}"
    from iceberg_ledger import demo
    demo.URI, demo.SCOPE = target_uri, scope
    index, _, resources = fixture("polaris", args.scale)
    demo.URI, demo.SCOPE = URI, SCOPE
    s3 = boto3.client("s3", endpoint_url=args.endpoint, region_name="us-east-1",
                      aws_access_key_id=os.environ.get("BENCHMARK_S3_KEY", "ledger-admin"),
                      aws_secret_access_key=os.environ.get("BENCHMARK_S3_SECRET", "ledger-local-minio"))
    s3.create_bucket(Bucket=bucket)
    s3.put_bucket_versioning(Bucket=bucket, VersioningConfiguration={"Status": "Enabled"})
    retained = {target_uri + f"data/day=2026-12-08/part-{i:05d}.parquet" for i in range(max(3, args.scale))}
    retired = {target_uri + f"data/day=2026-10-01/retired-{i:05d}.parquet" for i in range(args.scale)}
    delete_files = {target_uri + f"data/day=2026-10-01/position-delete-{i:05d}.parquet" for i in range(args.scale)}
    hidden = set(sorted(retired)[::10])
    absent = set(sorted(retired)[1::10])
    known_leaks = (retired - absent) | delete_files | {
        target_uri + name for name in ("metadata/00001.metadata.json", "metadata/snap-1-data.avro",
                                       "metadata/snap-1-list.avro", "metadata/old-delete-manifest.avro")
    }
    seed = {path: resources.get(path, b"x" * 128) for path in (
        retained | delete_files | (retired - absent) | set(resources)
    )}
    key = lambda uri: uri.split("/", 3)[3]
    start = time.perf_counter()

    def put(task):
        path, content = task
        s3.put_object(Bucket=bucket, Key=key(path), Body=content)
        if path in hidden:
            s3.delete_object(Bucket=bucket, Key=key(path))

    try:
        with ThreadPoolExecutor(max_workers=24) as executor:
            list(executor.map(put, seed.items()))
        seed_seconds = time.perf_counter() - start
        start = time.perf_counter()
        captured = capture_bundle(
            s3, scope, [Root.model_validate(root.model_dump()) for root in index.roots],
            targets=index.targets, ownership_complete=True, source="Local synthetic benchmark",
        )
        capture_seconds = time.perf_counter() - start
        bundle = read_bundle(captured)
        options = AnalysisOptions(minimum_age_hours=0)
        times = []
        for _ in range(args.repeats):
            start = time.perf_counter()
            report = analyze(bundle, options)
            times.append(time.perf_counter() - start)
        process = psutil.Process()
        tracemalloc.start()
        measured = analyze(bundle, options)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert measured == report
        detected = {row["path"] for row in report["findings"] if row["eligibleEstimate"]}
        purged = {row["path"] for row in report["proof"] if row["status"] == VERIFIED}
        proof_retained = {row["path"] for row in report["proof"] if row["status"] == RETAINED}
        tp, fp, fn = len(known_leaks & detected), len(detected - known_leaks), len(known_leaks - detected)
        assert fp == fn == 0 and purged == absent and proof_retained == set(index.targets) - absent
        wasted_bytes = sum(len(seed[path]) for path in known_leaks)
        assert wasted_bytes == report["summary"]["wastedBytes"]
        median = statistics.median(times)
        build_info = f"{platform.system()} {platform.machine()} · Python {platform.python_version()}"
        result = f"""# Reproducible reconciliation benchmark

Measured {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')} on {build_info}.
Loopback MinIO S3 API, versioning enabled. Real Iceberg-format Avro metadata, small placeholder object bodies, and independently seeded expected leaks. Timing excludes application UI, PDF export, and cross-region latency.

| Metric | Measured |
| --- | ---: |
| Object keys seeded | {len(seed):,} |
| Inventory versions including markers | {len(bundle.inventory.versions):,} |
| Intentional noncurrent-version cases | {len(hidden):,} |
| Known physically absent proof targets | {len(absent):,} |
| True positive / false positive / false negative leaks | {tp:,} / {fp:,} / {fn:,} |
| Recoverable bytes, exact fixture ground truth | {wasted_bytes:,} |
| Seed time | {seed_seconds:.3f} s |
| Live metadata and inventory capture time | {capture_seconds:.3f} s |
| Reconciliation median, {args.repeats} runs | {median:.4f} s |
| Version rows per second, median | {len(bundle.inventory.versions) / median:,.0f} |
| Python allocation peak, separate measured run | {peak / 1024**2:.2f} MiB |
| Process RSS after scan | {process.memory_info().rss / 1024**2:.2f} MiB |

Run again with `python benchmarks/run.py` against the local Compose MinIO service.
The seeded bucket is unique to the benchmark and is removed using its captured version IDs afterwards.
"""
        args.out.write_text(result, encoding="utf-8")
        print(result)
    finally:
        for page in s3.get_paginator("list_object_versions").paginate(Bucket=bucket):
            versions = page.get("Versions", []) + page.get("DeleteMarkers", [])
            if versions:
                s3.delete_objects(Bucket=bucket, Delete={"Objects": [
                    {"Key": item["Key"], "VersionId": item["VersionId"]} for item in versions
                ], "Quiet": True})
        s3.delete_bucket(Bucket=bucket)


if __name__ == "__main__":
    main()
