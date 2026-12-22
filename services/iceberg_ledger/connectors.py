from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from time import sleep

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, PaginationError

from .bundle import (
    MAX_EXPANDED,
    MAX_MEMBER,
    MAX_MEMBERS,
    MAX_TABLES,
    BundleError,
    BundleIndex,
    Root,
    metadata_json,
    write_bundle,
)
from .graph import iceberg_records, walk_roots
from .model import Inventory, Scope, Version, canonical_uri, location

CLIENT_CONFIG = Config(connect_timeout=5, read_timeout=25, retries={"mode": "standard", "max_attempts": 3})


def s3_client(region=None, endpoint=None, session=None):
    return (session or boto3.Session()).client(
        "s3", region_name=region, endpoint_url=endpoint, config=CLIENT_CONFIG,
    )


def list_inventory(s3, scope: Scope) -> Inventory:
    args = {"Bucket": scope.bucket, "Prefix": scope.prefix}
    versions = []
    coverage = "complete"
    versioning = "Unknown"
    try:
        versioning = s3.get_bucket_versioning(Bucket=scope.bucket).get("Status", "Unversioned")
        for page in s3.get_paginator("list_object_versions").paginate(**args):
            for marker, field in ((False, "Versions"), (True, "DeleteMarkers")):
                for item in page.get(field, []):
                    if len(versions) >= 200_000:
                        raise BundleError("Object-version inventory exceeds 200,000 rows")
                    versions.append(Version(
                        key=item["Key"], version=item["VersionId"], bytes=item.get("Size", 0), latest=item["IsLatest"],
                        marker=marker, modified=item["LastModified"], storage_class=item.get("StorageClass", "STANDARD"),
                    ))
        if versioning == "Unversioned" and not versions:
            for page in s3.get_paginator("list_objects_v2").paginate(**args):
                for item in page.get("Contents", []):
                    if len(versions) >= 200_000:
                        raise BundleError("Object inventory exceeds 200,000 rows")
                    versions.append(Version(key=item["Key"], version="null", bytes=item["Size"], latest=True,
                                            modified=item["LastModified"],
                                            storage_class=item.get("StorageClass", "STANDARD")))
    except PaginationError:
        coverage = "incomplete"
    except ClientError as error:
        code = error.response["Error"]["Code"]
        if code not in {"403", "AccessDenied", "AllAccessDisabled", "UnauthorizedAccess"}:
            raise
        coverage = "permission_denied"
    return Inventory(scope=scope, versions=versions, coverage=coverage, captured_at=datetime.now(UTC),
                     versioning=versioning)


class GlueScopeCoverageError(BundleError):
    """Glue discovery cannot establish complete scoped coverage."""


def glue_roots(glue, catalog, namespaces, scope: Scope):
    roots = []
    for namespace in sorted(namespaces):
        for page in glue.get_paginator("get_tables").paginate(CatalogId=catalog, DatabaseName=namespace):
            for table in page.get("TableList", []):
                uri = table.get("Parameters", {}).get("metadata_location")
                if not uri:
                    if str(table.get("Parameters", {}).get("table_type", "")).upper() == "ICEBERG":
                        raise GlueScopeCoverageError("A Glue Iceberg table has no metadata location; verify catalog coverage.")
                    continue
                bucket, key = location(uri)
                if bucket == scope.bucket and key.startswith(scope.prefix):
                    roots.append(Root(catalog=catalog, namespace=namespace, table=table["Name"], metadata=uri))
                else:
                    # Glue metadata can live outside the data prefix. A table
                    # with overlapping storage cannot be safely omitted from
                    # a scoped reachability scan.
                    storage = (table.get("StorageDescriptor") or {}).get("Location")
                    if storage and storage.startswith(("s3://", "s3a://", "s3n://")):
                        try:
                            storage_bucket, storage_key = location(storage.rstrip("/") + "/_scope_probe")
                            storage_prefix = storage_key.removesuffix("_scope_probe")
                        except ValueError:
                            raise BundleError("Glue table storage location is not a supported S3 URI") from None
                        overlaps = storage_bucket == scope.bucket and (
                            storage_prefix.startswith(scope.prefix) or scope.prefix.startswith(storage_prefix))
                    else:
                        overlaps = False
                    if overlaps:
                        raise GlueScopeCoverageError(
                            "A Glue table overlaps the selected prefix but its metadata is outside it. "
                            "Choose a dedicated scope containing its metadata or use an offline bundle."
                        )
                if len(roots) > MAX_TABLES:
                    raise BundleError(f"Scope contains more than {MAX_TABLES} Glue tables")
    return sorted(roots, key=lambda root: (root.catalog, root.namespace, root.table, root.metadata))


def capture_bundle(s3, scope, roots, *, targets=(), ownership_complete=False,
                   root_check=None, selector="Explicit baseline candidates", selection=None,
                   settle_seconds=0, source="Live S3", confirmed_empty=False):
    resources = {}
    identities = {}
    total_size = 0
    active_roots = [root for root in roots if not root.baseline]

    def read(uri):
        nonlocal total_size
        uri = canonical_uri(uri)
        if uri in resources:
            return resources[uri]
        bucket, key = location(uri)
        if bucket != scope.bucket or not key.startswith(scope.prefix):
            raise BundleError("Manifest outside declared prefix")
        if "metadata" not in key.removeprefix(scope.prefix).split("/")[:-1]:
            raise BundleError("The live connector reads only conventional Iceberg metadata directories")
        if not key.endswith((".json", ".json.gz", ".avro")) or len(resources) >= MAX_MEMBERS - 2:
            raise BundleError("Unsupported or excessive metadata objects")
        # Preserve provider error codes so the worker can distinguish access
        # failures and missing objects from retryable service errors.
        response = s3.get_object(Bucket=bucket, Key=key)
        with response["Body"] as body:
            raw = body.read(MAX_MEMBER + 1)
        total_size += len(raw)
        if len(raw) > MAX_MEMBER or total_size > MAX_EXPANDED:
            raise BundleError("Metadata capture exceeded size limit")
        resources[uri] = raw
        identities[uri] = (response.get("ETag"), response.get("VersionId"))
        return raw

    first = list_inventory(s3, scope)
    graph = walk_roots(roots, read)
    if settle_seconds:
        sleep(settle_seconds)
    after = list_inventory(s3, scope)
    sort_versions = lambda inventory: sorted((obj.key, obj.version, obj.bytes, obj.latest, obj.marker,
                                               obj.storage_class, obj.modified) for obj in inventory.versions)
    stable = (first.coverage == after.coverage == "complete" and first.versioning == after.versioning
              and sort_versions(first) == sort_versions(after))
    if root_check:
        stable = stable and active_roots == root_check()
    # Recheck every metadata object used by the graph, including manifest lists
    # and manifests. A root can remain unchanged while a referenced object changes.
    if any(canonical_uri(root.metadata) not in identities for root in roots):
        stable = False
    def unchanged(entry):
        uri, identity = entry
        bucket, key = location(uri)
        try:
            response = s3.head_object(Bucket=bucket, Key=key)
            return bool(identity[0]) and identity == (response.get("ETag"), response.get("VersionId"))
        except ClientError:
            return False

    # Bound concurrent read-only HEAD requests for large manifest sets.
    with ThreadPoolExecutor(max_workers=8) as pool:
        stable = all(pool.map(unchanged, identities.items())) and stable
    discovered = targets if targets or selection else sorted(graph.baselines - set(graph.links))
    if selection:
        selector = "Baseline table, partition or retention window"
    elif not targets:
        selector = "Unreferenced paths inferred from the baseline"
    ownership_complete = ownership_complete and bool(active_roots or root_check or confirmed_empty)
    index = BundleIndex(roots=roots, targets=list(discovered), selector=selector, selection=selection,
                        ownership_complete=ownership_complete, observations_stable=stable, source=source)
    # Include valid metadata containers only. The engine will flag missing/corrupt graph inputs.
    safe_resources = {}
    for uri, raw in resources.items():
        try:
            if uri.endswith(".avro"):
                next(iter(iceberg_records(raw)), None)
            else:
                metadata_json(raw)
        except (KeyError, OSError, ValueError, TypeError, EOFError, RuntimeError):
            continue
        safe_resources[uri] = raw
    return write_bundle(index, after, safe_resources)
