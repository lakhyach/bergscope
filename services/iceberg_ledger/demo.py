import hashlib
import io
import json
from datetime import UTC, datetime, timedelta
from functools import lru_cache

from fastavro import writer

from .bundle import BundleIndex, Root, write_bundle
from .model import Inventory, Scope, Version

SCOPE = Scope(bucket="ledger-demo", prefix="warehouse/events")
URI = f"s3://{SCOPE.bucket}/{SCOPE.prefix}"
NOW = datetime(2026, 12, 9, 6, 30, tzinfo=UTC)
DEMO_NAMES = ("polaris", "versioning", "clean")

MANIFEST_LIST = {
    "name": "manifest_file", "type": "record",
    "fields": [
        {"name": "manifest_path", "type": "string", "field-id": 500},
        {"name": "manifest_length", "type": "long", "field-id": 501},
        {"name": "partition_spec_id", "type": "int", "field-id": 502},
        {"name": "content", "type": "int", "field-id": 517},
        {"name": "sequence_number", "type": "long", "field-id": 515},
        {"name": "min_sequence_number", "type": "long", "field-id": 516},
        {"name": "added_snapshot_id", "type": "long", "field-id": 503},
        {"name": "added_files_count", "type": "int", "field-id": 504},
        {"name": "existing_files_count", "type": "int", "field-id": 505},
        {"name": "deleted_files_count", "type": "int", "field-id": 506},
        {"name": "added_rows_count", "type": "long", "field-id": 512},
        {"name": "existing_rows_count", "type": "long", "field-id": 513},
        {"name": "deleted_rows_count", "type": "long", "field-id": 514},
    ],
}
MANIFEST = {
    "name": "manifest_entry", "type": "record",
    "fields": [
        {"name": "status", "type": "int", "field-id": 0},
        {"name": "snapshot_id", "type": ["null", "long"], "field-id": 1},
        {"name": "sequence_number", "type": ["null", "long"], "field-id": 3},
        {"name": "file_sequence_number", "type": ["null", "long"], "field-id": 4},
        {"name": "data_file", "field-id": 2, "type": {
            "name": "r2", "type": "record",
            "fields": [
                {"name": "content", "type": "int", "field-id": 134},
                {"name": "file_path", "type": "string", "field-id": 100},
                {"name": "file_format", "type": "string", "field-id": 101},
                {"name": "partition", "type": {"type": "record", "name": "r102", "fields": [
                    {"name": "day", "type": "string", "field-id": 1000},
                ]}, "field-id": 102},
                {"name": "record_count", "type": "long", "field-id": 103},
                {"name": "file_size_in_bytes", "type": "long", "field-id": 104},
            ],
        }},
    ],
}


def avro(schema, rows, sync_label):
    buffer = io.BytesIO()
    writer(buffer, schema, rows, codec="null", sync_marker=hashlib.sha256(sync_label.encode()).digest()[:16])
    return buffer.getvalue()


def fixture(scenario="polaris", scale=1):
    if scenario not in DEMO_NAMES:
        raise ValueError("Unknown sample scenario")
    resources = {}
    baseline = URI + "metadata/00001.metadata.json"
    active = URI + "metadata/00002.metadata.json"
    retained = [URI + f"data/day=2026-12-08/part-{index:05d}.parquet" for index in range(max(3, scale))]
    old_files = [URI + f"data/day=2026-10-01/retired-{index:05d}.parquet" for index in range(scale)]
    old_deletes = [URI + f"data/day=2026-10-01/position-delete-{index:05d}.parquet" for index in range(scale)]
    old_delete_manifest = URI + "metadata/old-delete-manifest.avro"

    def entry(path, content, status, snapshot):
        return {"status": status, "snapshot_id": snapshot, "sequence_number": snapshot,
                "file_sequence_number": snapshot, "data_file": {
                    "content": content, "file_path": path, "file_format": "PARQUET",
                    "partition": {"day": path.split("day=")[1].split("/")[0]},
                    "record_count": 210, "file_size_in_bytes": 64_000_000,
                }}

    for snapshot, root in ((1, baseline), (2, active)):
        data_manifest = URI + f"metadata/snap-{snapshot}-data.avro"
        data_entries = [entry(path, 0, 1, snapshot) for path in retained]
        data_entries += [entry(path, 0, 1 if snapshot == 1 else 2, snapshot) for path in old_files]
        resources[data_manifest] = avro(MANIFEST, data_entries, data_manifest)
        manifests = [(data_manifest, 0, len(data_entries))]
        if snapshot == 1:
            resources[old_delete_manifest] = avro(
                MANIFEST, [entry(path, 1, 1, snapshot) for path in old_deletes], old_delete_manifest,
            )
            manifests.append((old_delete_manifest, 1, len(old_deletes)))
        manifest_list = URI + f"metadata/snap-{snapshot}-list.avro"
        resources[manifest_list] = avro(MANIFEST_LIST, [{
            "manifest_path": path, "manifest_length": len(resources[path]), "partition_spec_id": 0,
            "content": content, "sequence_number": snapshot, "min_sequence_number": snapshot,
            "added_snapshot_id": snapshot, "added_files_count": count, "existing_files_count": 0,
            "deleted_files_count": 0, "added_rows_count": count * 210, "existing_rows_count": 0,
            "deleted_rows_count": 0,
        } for path, content, count in manifests], manifest_list)
        resources[root] = json.dumps({
            "format-version": 2, "table-uuid": "be51863a-ed92-4e04-9ec1-29ff378d0830",
            "location": URI.rstrip("/"), "last-sequence-number": snapshot, "last-updated-ms": int(NOW.timestamp()*1000),
            "last-column-id": 2, "current-schema-id": 0,
            "schemas": [{"type": "struct", "schema-id": 0, "fields": [
                {"id": 1, "name": "event_id", "type": "string", "required": True},
                {"id": 2, "name": "day", "type": "string", "required": True},
            ]}], "default-spec-id": 0, "last-partition-id": 1000, "partition-specs": [
                {"spec-id": 0, "fields": [{"source-id": 2, "field-id": 1000, "name": "day", "transform": "identity"}]},
            ], "default-sort-order-id": 0, "sort-orders": [{"order-id": 0, "fields": []}],
            "properties": {"history.expire.max-snapshot-age-ms": "604800000", "write.delete.mode": "merge-on-read"},
            "current-snapshot-id": snapshot, "refs": {"main": {"type": "branch", "snapshot-id": snapshot}},
            "snapshots": [{"snapshot-id": snapshot, "sequence-number": snapshot, "timestamp-ms": int(
                NOW.timestamp()*1000), "manifest-list": manifest_list, "summary": {"operation": "append"}}],
        }).encode()

    def version(path, byte_count, identifier="v001", latest=True, marker=False):
        return Version(key=path.split("/", 3)[3], version=identifier, bytes=byte_count, latest=latest,
                       marker=marker, modified=NOW - timedelta(days=31))

    active_meta = [active, URI + "metadata/snap-2-data.avro", URI + "metadata/snap-2-list.avro"]
    versions = [version(path, len(resources[path])) for path in active_meta]
    versions.extend(version(path, 128_000_000_000 if scale == 1 else 2048) for path in retained)
    targets = old_files + old_deletes + [old_delete_manifest]
    if scenario == "polaris":
        versions.extend(version(path, 48_000_000_000 if scale == 1 else 1536) for path in old_files + old_deletes)
        versions.append(version(old_delete_manifest, len(resources[old_delete_manifest])))
    elif scenario == "versioning":
        for path in old_files:
            versions.extend([version(path, 64_000_000_000, latest=False), version(path, 0, "delete", marker=True)])
    roots = [
        Root(catalog="demo", namespace="warehouse", table="events", metadata=active),
        Root(catalog="demo", namespace="warehouse", table="events", metadata=baseline, baseline=True),
    ]
    index = BundleIndex(roots=roots, ownership_complete=True, observations_stable=True,
                        source="Synthetic sandbox", selector="October retention batch", targets=targets)
    inventory = Inventory(scope=SCOPE, versions=versions, coverage="complete", captured_at=NOW, versioning="Enabled")
    return index, inventory, resources


@lru_cache(maxsize=3)
def demo_bundle(scenario):
    return write_bundle(*fixture(scenario))
