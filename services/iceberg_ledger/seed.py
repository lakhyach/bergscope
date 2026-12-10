"""Seed a versioned local fixture. This command has no production target option."""

import os

import boto3

from .connectors import list_inventory
from .demo import fixture


def main():
    if os.environ.get("LOCAL_DEMO_SEED") != "true":
        raise SystemExit("Run the Compose-only demo seed service")
    s3 = boto3.client(
        "s3", endpoint_url="http://minio:9000", region_name="us-east-1",
        aws_access_key_id="ledger-admin", aws_secret_access_key="ledger-local-minio",
    )
    index, fixture_inventory, metadata = fixture("versioning")
    scope = fixture_inventory.scope
    stored = list_inventory(s3, scope)
    if stored.coverage != "complete":
        raise RuntimeError("Local demo inventory was not available")
    keys = {item.key for item in stored.versions}
    markers = {item.key for item in stored.versions if item.marker and item.latest}
    for uri, body in metadata.items():
        key = uri.split("/", 3)[3]
        if key not in keys:
            s3.put_object(Bucket=scope.bucket, Key=key, Body=body, Metadata={"demo": "true"})
    for entry in sorted(fixture_inventory.versions, key=lambda item: item.marker):
        if entry.key in keys and not entry.marker:
            continue
        if entry.marker and entry.key not in markers:
            s3.delete_object(Bucket=scope.bucket, Key=entry.key)
        elif not entry.marker and entry.key.endswith(".parquet"):
            s3.put_object(Bucket=scope.bucket, Key=entry.key, Body=b"synthetic placeholder")
    print(f"Seeded versioned fixture in {scope.bucket}/{scope.prefix} ({len(index.roots)} metadata roots)")


if __name__ == "__main__":
    main()
