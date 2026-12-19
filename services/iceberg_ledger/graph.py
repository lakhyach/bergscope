import io
from collections import defaultdict
from dataclasses import dataclass, field

from fastavro import reader

from .avro_bounds import validate_avro
from .bundle import BundleError, Root, metadata_json
from .model import canonical_uri

MAX_AVRO_ROWS = 250_000
MAX_SNAPSHOTS = 4000


@dataclass
class Graph:
    links: dict[str, set[tuple[str, str, str, str, str]]] = field(default_factory=lambda: defaultdict(set))
    retired: dict[str, str] = field(default_factory=dict)
    baselines: set[str] = field(default_factory=set)
    baseline_kinds: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    baseline_owners: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    baseline_partitions: dict[str, list[tuple[str, dict]]] = field(default_factory=lambda: defaultdict(list))
    policy: dict[str, dict] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


def iceberg_records(raw, *, validated=False):
    if not validated:
        validate_avro(raw)
    for index, record in enumerate(reader(io.BytesIO(raw))):
        if index >= MAX_AVRO_ROWS:
            raise BundleError("Manifest row limit exceeded")
        yield record


def walk_roots(roots, load, *, check_qualified_names=True, qualified_baselines=False):
    graph = Graph()
    list_cache = {}
    manifest_cache = {}
    decoded_bytes = 0
    edge_count = 0

    def records(path):
        nonlocal decoded_bytes
        raw = load(path)
        decoded_bytes += validate_avro(raw)
        if decoded_bytes > 128 * 1024**2:
            raise BundleError("Scan exceeds the expanded manifest budget")
        return list(iceberg_records(raw, validated=True))

    def walk(root: Root):
        identity = f"{root.catalog}.{root.namespace}.{root.table}"
        baseline_owner = identity if qualified_baselines else root.table
        metadata = metadata_json(load(root.metadata))
        if metadata.get("format-version") not in {1, 2}:
            raise BundleError("Only Iceberg format versions 1 and 2 are supported")
        if "table-uuid" not in metadata or "location" not in metadata:
            raise BundleError("Incomplete Iceberg table metadata")
        root_uri = canonical_uri(root.metadata)
        canonical_uri(metadata["location"])
        snapshots = metadata.get("snapshots", [])
        if len(snapshots) > MAX_SNAPSHOTS:
            raise BundleError("Snapshot limit exceeded")
        snapshots_by_id = {snapshot["snapshot-id"]: snapshot for snapshot in snapshots}
        if len(snapshots_by_id) != len(snapshots):
            raise BundleError("Duplicate snapshot IDs")
        refs = metadata.get("refs", {})
        for config in refs.values():
            if config["snapshot-id"] not in snapshots_by_id:
                raise BundleError("A retained ref points to a missing snapshot")
        current = metadata.get("current-snapshot-id", -1)
        if current not in {-1, None} and current not in snapshots_by_id:
            raise BundleError("Current snapshot is missing")
        if not root.baseline:
            graph.policy[identity] = {
                "tableUuid": metadata["table-uuid"],
                "properties": {key: value for key, value in metadata.get("properties", {}).items()
                               if key.startswith(("history.expire.", "write.delete.", "write.update.", "write.merge."))},
                "refs": {name: {key: val for key, val in config.items() if key != "snapshot-id"}
                         for name, config in refs.items()},
            }

        def edge(uri, snapshot_id, kind, via=""):
            nonlocal edge_count
            edge_count += 1
            if edge_count > 250_000:
                raise BundleError("Scan exceeds the lineage edge budget")
            uri = canonical_uri(uri)
            if root.baseline:
                graph.baselines.add(uri)
                graph.baseline_kinds[uri].add(kind)
                graph.baseline_owners[uri].add(baseline_owner)
            else:
                graph.links[uri].add((identity, str(snapshot_id), kind, via, root_uri))

        edge(root_uri, current, "table-metadata")
        protected_metadata = [item["metadata-file"] for item in metadata.get("metadata-log", [])]
        protected_metadata += [
            item["statistics-path"] for key in ("statistics", "partition-statistics")
            for item in metadata.get(key, [])
        ]
        for uri in protected_metadata:
            edge(uri, current, "metadata-history-or-statistics", root_uri)
        for snapshot_id, snapshot in snapshots_by_id.items():
            if snapshot.get("manifest-list"):
                path = canonical_uri(snapshot["manifest-list"])
                edge(path, snapshot_id, "manifest-list", root_uri)
                if path not in list_cache:
                    list_cache[path] = records(path)
                manifests = [(item["manifest_path"], item.get("content", 0), path) for item in list_cache[path]]
            elif "manifests" in snapshot:
                manifests = [(path, 0, root_uri) for path in snapshot["manifests"]]
            else:
                raise BundleError("Snapshot has no manifest list")
            for manifest, content, parent in manifests:
                if content not in (0, 1):
                    raise BundleError("Unsupported manifest content")
                manifest = canonical_uri(manifest)
                edge(manifest, snapshot_id, "delete-manifest" if content else "data-manifest", parent)
                if manifest not in manifest_cache:
                    manifest_cache[manifest] = records(manifest)
                for item in manifest_cache[manifest]:
                    status = item["status"]
                    file = item["data_file"]
                    uri = canonical_uri(file["file_path"])
                    file_content = file.get("content", 0)
                    if file_content not in (0, 1, 2) or bool(file_content) != bool(content):
                        raise BundleError("Manifest and file content types disagree")
                    kind = ("data-file", "position-delete-file", "equality-delete-file")[file_content]
                    if status in (0, 1):
                        edge(uri, snapshot_id, kind, manifest)
                        if root.baseline:
                            graph.baseline_partitions[uri].append((baseline_owner, file.get("partition") or {}))
                    elif status == 2:
                        graph.retired[uri] = "removed-manifest-entry"
                    else:
                        raise BundleError("Unknown Iceberg manifest entry status")

    identities = set()
    policy_names = {}
    for root in roots:
        identity = (root.catalog, root.namespace, root.table, root.baseline)
        if identity in identities:
            graph.errors.append(f"{root.table}: duplicate root")
            continue
        identities.add(identity)
        if check_qualified_names and (not root.baseline or qualified_baselines):
            name = f"{root.catalog}.{root.namespace}.{root.table}"
            name_key = (name, root.baseline)
            if name_key in policy_names and policy_names[name_key] != identity:
                graph.errors.append("Ambiguous qualified table identity")
            policy_names[name_key] = identity
        try:
            walk(root)
        except (ValueError, OSError, KeyError, TypeError, EOFError, RuntimeError, OverflowError, IndexError):
            graph.errors.append(f"{root.table}: unreadable or incomplete Iceberg metadata")
    return graph
