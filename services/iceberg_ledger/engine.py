from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from .graph import walk_roots
from .model import AnalysisOptions, canonical_uri

VERIFIED = "Verified Purged"
RETAINED = "Retained / Leaked"
INCONCLUSIVE = "Inconclusive (Permission / Lifecycle Pending)"


def selected_targets(graph, selection):
    if selection.table and not selection.partition and not selection.before:
        found = {path for path, owners in graph.baseline_owners.items() if selection.table in owners}
        return found, not found
    targets = set()
    incomplete = False
    for path, partitions in graph.baseline_partitions.items():
        for table, partition in partitions:
            if selection.table and selection.table != table:
                continue
            if any(key not in partition for key in selection.partition):
                incomplete = True
                continue
            if any(str(partition[key]) != value for key, value in selection.partition.items()):
                continue
            if selection.before:
                try:
                    day = partition[selection.day_field]
                    if isinstance(day, int) and not isinstance(day, bool):
                        day = date(1970, 1, 1) + timedelta(days=day)
                    elif isinstance(day, str):
                        day = date.fromisoformat(day)
                    if not isinstance(day, date):
                        raise TypeError("Unknown partition date")
                    if day >= selection.before:
                        continue
                except (KeyError, ValueError, TypeError, OverflowError):
                    incomplete = True
                    continue
            targets.add(path)
    return targets, incomplete or not targets


def analyze(bundle, options: AnalysisOptions, *, engine_version: str = "0.1.6"):
    if engine_version not in {"0.1.0", "0.1.1", "0.1.2", "0.1.3", "0.1.4", "0.1.5", "0.1.6"}:
        raise ValueError("Unsupported evidence engine version")
    graph = walk_roots(bundle.index.roots, bundle.load, check_qualified_names=engine_version in {"0.1.4", "0.1.5", "0.1.6"},
                       qualified_baselines=engine_version in {"0.1.5", "0.1.6"})
    scope = bundle.inventory.scope
    prefix = f"s3://{scope.bucket}/{scope.prefix}"
    inventory = defaultdict(list)
    for version in bundle.inventory.versions:
        if not version.marker:
            inventory[f"s3://{scope.bucket}/{version.key}"].append(version)

    # Attribute current objects once. Historical versions need their own bucket
    # because the current path's lineage cannot identify their contents.
    mix = {"data": 0, "manifests": 0, "metadata": 0, "other": 0}
    counts = {"data": 0, "manifests": 0, "metadata": 0}
    snapshots = set()
    for uri, edges in graph.links.items():
        kinds = {edge[2] for edge in edges}
        if "data-file" in kinds:
            category = "data"
        elif kinds & {"manifest-list", "data-manifest", "delete-manifest"}:
            category = "manifests"
        elif kinds & {"table-metadata", "metadata-history-or-statistics"}:
            category = "metadata"
        else:
            category = "other"
        snapshots.update((table, snap) for table, snap, kind, _, _ in edges if "manifest" in kind)
        if category in counts:
            counts[category] += 1
        mix[category] += sum(v.bytes for v in inventory.get(uri, []) if v.latest)
    observed = sum(v.bytes for versions in inventory.values() for v in versions)
    mix["other"] += observed - sum(mix.values())
    issues = list(graph.errors)
    if engine_version in {"0.1.2", "0.1.3", "0.1.4", "0.1.5", "0.1.6"} and options.lifecycle_pending:
        issues.append("Lifecycle processing is pending")
    if not bundle.index.ownership_complete:
        issues.append("Catalog ownership is incomplete for this prefix")
    if not bundle.index.observations_stable:
        issues.append("Catalog or inventory checkpoint is incomplete")
    if bundle.inventory.coverage != "complete" or bundle.inventory.versioning == "Unknown":
        issues.append("Object-version inventory is incomplete")
    dangling = sorted(uri for uri in graph.links if uri.startswith(prefix) and not any(
        version.latest for version in inventory.get(uri, [])
    )) if bundle.inventory.coverage == "complete" else []
    if engine_version in {"0.1.3", "0.1.4", "0.1.5", "0.1.6"} and dangling:
        issues.append(f"{len(dangling)} referenced objects have no current version in the captured inventory")
    targets = {canonical_uri(target) for target in bundle.index.targets}
    if bundle.index.selection:
        selection = bundle.index.selection
        if engine_version in {"0.1.5", "0.1.6"} and selection.table:
            owners = {(root.catalog, root.namespace, root.table) for root in bundle.index.roots if root.baseline}
            matches = [(catalog, namespace, table) for catalog, namespace, table in owners
                       if selection.table in {table, f"{catalog}.{namespace}.{table}"}]
            if len(matches) != 1:
                issues.append("Baseline table selector is ambiguous or missing; use a unique qualified table name")
                selection = None
            else:
                selection = selection.model_copy(update={"table": ".".join(matches[0])})
        if selection is not None:
            additional, missing = selected_targets(graph, selection)
            targets.update(additional)
            if missing:
                issues.append("Baseline cannot fully resolve the declared table, partition or date window")
    complete = not issues
    proof = []
    for uri in sorted(targets):
        references = graph.links.get(uri, set())
        versions = inventory.get(uri, [])
        if references or versions:
            status = RETAINED
            rationale = "Snapshot reachability or a surviving object version was observed"
        elif not uri.startswith(prefix) or not complete or uri not in graph.baselines or options.lifecycle_pending:
            status = INCONCLUSIVE
            rationale = "Scope, before-state, or lifecycle evidence is incomplete"
        else:
            status = VERIFIED
            rationale = "Absent from declared retained snapshots and all captured object versions"
        proof.append({"path": uri, "status": status, "reason": rationale})

    leftovers = []
    costs = Decimal(0)
    rate_divisor = Decimal(2**30 if options.rate_unit == "GiB" else 10**9)
    leak_bytes = 0
    unpriced_bytes = 0
    for uri, versions in sorted(inventory.items()):
        references = graph.links.get(uri, set())
        for version in versions:
            if references and version.latest:
                continue
            age_hours = (bundle.inventory.captured_at - version.modified).total_seconds() / 3600
            is_data = uri.lower().endswith((".avro", ".parquet", ".orc", ".puffin"))
            identified = bool(references or uri in graph.retired or uri in graph.baselines or is_data)
            if not identified:
                continue
            # A reachable path hidden by a delete marker may indicate data loss. Its older
            # versions remain recovery material and are never counted as recoverable cost.
            recoverable = (complete and (engine_version == "0.1.0" or not options.lifecycle_pending) and not references
                           and age_hours >= options.minimum_age_hours)
            category = (
                "retained-version" if not version.latest else
                "delete-manifest-remnant" if "delete-manifest" in graph.baseline_kinds.get(uri, ()) else
                "expired-snapshot-remnant" if uri in graph.baselines or uri in graph.retired else "unreferenced-file"
            )
            rate = options.rates.get(version.storage_class)
            billable_bytes = max(version.bytes, 128 * 1024) if version.storage_class in {
                "STANDARD_IA", "ONEZONE_IA", "GLACIER_IR"
            } else version.bytes
            dollars = (Decimal(billable_bytes) / rate_divisor * rate) if rate is not None else None
            if recoverable:
                leak_bytes += version.bytes
                if dollars is None:
                    unpriced_bytes += version.bytes
                else:
                    costs += dollars
            leftovers.append({
                "path": uri, "version": version.version, "bytes": version.bytes, "latest": version.latest,
                "storageClass": version.storage_class, "category": category, "eligibleEstimate": recoverable,
                "billableBytes": billable_bytes,
                "monthlyUsd": format(dollars, ".8f") if dollars is not None else None,
            })
            if engine_version == "0.1.6":
                blockers = []
                if references:
                    blockers.append("Path is referenced by captured metadata; preserve historical versions for recovery review")
                if not complete:
                    blockers.append("Capture coverage is incomplete")
                if options.lifecycle_pending:
                    blockers.append("Lifecycle processing is pending")
                if age_hours < options.minimum_age_hours:
                    blockers.append("Object version is younger than the configured safety window")
                leftovers[-1]["eligibilityReasons"] = blockers

    graph_edges = [
        {"path": uri, "table": table, "snapshot": snap, "kind": kind, "via": via, "metadata": root}
        for uri, edges in sorted(graph.links.items()) for table, snap, kind, via, root in sorted(edges)
    ]
    if any(entry["status"] == RETAINED for entry in proof):
        verdict = RETAINED
    elif proof and all(entry["status"] == VERIFIED for entry in proof):
        verdict = VERIFIED
    else:
        verdict = INCONCLUSIVE
    return {
        "schema": "iceberg-ledger/report-v1",
        "engine": engine_version,
        "scope": scope.model_dump(),
        "source": bundle.index.source,
        "selector": bundle.index.selector,
        "selection": bundle.index.selection.model_dump(mode="json") if bundle.index.selection else None,
        "capturedAt": bundle.inventory.captured_at.isoformat(),
        "inputSha256": bundle.digest,
        "options": options.model_dump(mode="json"),
        "verdict": verdict,
        "summary": {
            "observedBytes": observed,
            "storageMix": mix,
            "referenceCounts": counts,
            "snapshots": len(snapshots),
            "tables": len({(root.catalog, root.namespace, root.table)
                           for root in bundle.index.roots if not root.baseline}),
            "coverageIssues": len(issues),
            "objects": len(inventory),
            "versions": sum(len(versions) for versions in inventory.values()),
            "reachable": len(graph.links),
            "findings": len(leftovers),
            "wastedBytes": leak_bytes,
            "wastedGb": str(Decimal(leak_bytes) / Decimal(10**9)),
            "wastedGib": str(Decimal(leak_bytes) / Decimal(2**30)),
            "unpricedBytes": unpriced_bytes,
            "monthlyUsd": format(costs, ".8f"),
            "proofTargets": len(proof),
            "danglingReferences": len(dangling),
        },
        "coverageIssues": issues,
        "proof": proof,
        "findings": leftovers,
        "lineage": graph_edges,
        "danglingReferences": dangling,
        "policy": graph.policy,
    }
