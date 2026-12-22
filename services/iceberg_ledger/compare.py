"""Compare independently signed evidence without inferring cleanup or savings."""
from datetime import datetime
from decimal import Decimal, InvalidOperation

from .signing import verify


def table_identities(payload):
    """Return stable table identities while allowing retention properties to change."""
    policy = payload.get("policy")
    if not isinstance(policy, dict) or not policy:
        return None
    identities = {}
    for name, entry in policy.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("tableUuid"), str) or not entry["tableUuid"]:
            return None
        identities[name] = entry["tableUuid"]
    return identities


def finding_changes(left, right, limit=100, offset=0):
    """Compare observed versions by identity without inferring physical deletion."""
    def index(payload):
        return {(item["path"], item["version"]): item for item in payload.get("findings", [])
                if isinstance(item.get("path"), str) and isinstance(item.get("version"), str)}

    before, after = index(left), index(right)
    changes = []
    counts = {"new finding": 0, "no longer reported": 0, "changed finding": 0}
    fields = ("category", "eligibleEstimate", "bytes", "billableBytes", "latest", "storageClass", "monthlyUsd")
    # Older signed reports did not record reasons. Only compare them when both
    # captures support the field, so an engine upgrade alone does not flag drift.
    if left.get("engine") == right.get("engine") == "0.1.6":
        fields += ("eligibilityReasons",)
    for identity in sorted(before.keys() | after.keys()):
        old, new = before.get(identity), after.get(identity)
        if old is None:
            kind = "new finding"
        elif new is None:
            kind = "no longer reported"
        elif any(old.get(field) != new.get(field) for field in fields):
            kind = "changed finding"
        else:
            continue
        counts[kind] += 1
        changes.append({"path": identity[0], "version": identity[1], "change": kind,
                        "before": {field: old.get(field) for field in fields} if old else None,
                        "after": {field: new.get(field) for field in fields} if new else None})
    def impact(change):
        # Prioritize changes in candidate bytes for review, with deterministic ties.
        def candidate(state):
            size = state.get("bytes") if state else None
            return size if state and state.get("eligibleEstimate") is True and type(size) is int else 0
        return (-abs(candidate(change["after"]) - candidate(change["before"])), change["path"], change["version"])

    changes.sort(key=impact)
    start = max(0, offset)
    return {"total": len(changes), "counts": counts, "offset": start,
            "rows": changes[start:start + max(0, limit)],
            "ordering": "largest absolute change in candidate bytes first"}


def proof_changes(left, right, limit=100, offset=0):
    """Compare explicit deletion targets, including targets missing from either capture."""
    def index(payload):
        return {entry["path"]: entry for entry in payload.get("proof", [])
                if isinstance(entry, dict) and isinstance(entry.get("path"), str)}

    before, after = index(left), index(right)
    changes = []
    transitions = {}
    for path in sorted(before.keys() | after.keys()):
        old, new = before.get(path), after.get(path)
        if old != new:
            changes.append({"path": path, "before": old, "after": new})
            transition = (old.get("status", "Unknown") if old else "Not requested",
                          new.get("status", "Unknown") if new else "Not requested")
            transitions[transition] = transitions.get(transition, 0) + 1
    start = max(0, offset)
    return {"total": len(changes), "unchanged": len(before.keys() | after.keys()) - len(changes),
            "transitions": [{"before": a, "after": b, "count": count}
                            for (a, b), count in sorted(transitions.items())],
            "offset": start, "rows": changes[start:start + max(0, limit)]}


def class_changes(left, right):
    """Compare eligible candidate bytes by storage class across both signed captures."""
    def summarize(payload):
        groups = {}
        for finding in payload.get("findings", []):
            if finding.get("eligibleEstimate") is not True:
                continue
            name = finding.get("storageClass") or "Unknown"
            group = groups.setdefault(name, {"bytes": 0, "unpricedBytes": 0})
            size = finding["bytes"]
            group["bytes"] += size
            if finding.get("monthlyUsd") is None:
                group["unpricedBytes"] += size
        return groups

    before, after = summarize(left), summarize(right)
    empty = {"bytes": 0, "unpricedBytes": 0}
    rows = []
    for name in sorted(before.keys() | after.keys()):
        a, b = before.get(name, empty), after.get(name, empty)
        rows.append({"storageClass": name, "before": a, "after": b,
                     "deltaBytes": b["bytes"] - a["bytes"]})
    return sorted(rows, key=lambda row: (-abs(row["deltaBytes"]), row["storageClass"]))


def policy_changes(left, right):
    """Show observed retention property and ref-policy changes for matching tables."""
    before, after = left.get("policy") or {}, right.get("policy") or {}
    changes = []
    for table in sorted(before.keys() & after.keys()):
        for section in ("properties", "refs"):
            a, b = before[table].get(section), after[table].get(section)
            if not isinstance(a, dict) or not isinstance(b, dict):
                continue
            for name in sorted(a.keys() | b.keys()):
                if a.get(name) != b.get(name) or (name in a) != (name in b):
                    changes.append({"table": table, "section": section, "name": name,
                                    "before": a.get(name), "after": b.get(name),
                                    "beforePresent": name in a, "afterPresent": name in b})
    return changes


def lineage_changes(left, right, limit=100, offset=0):
    """Compare recorded edges, without inferring physical deletion from absence."""
    fields = ("table", "snapshot", "kind", "via", "path")

    def edges(payload):
        result = {}
        for edge in payload.get("lineage", []):
            if isinstance(edge, dict):
                # A new table metadata root can refer to the same retained object.
                # Keep its provenance for display without treating that root as a new edge.
                normalized = {**edge}
                if edge.get("kind") in {"table-metadata", "metadata-history-or-statistics", "manifest-list"}:
                    normalized["via"] = ""
                    if edge.get("kind") in {"table-metadata", "metadata-history-or-statistics"}:
                        normalized["snapshot"] = ""
                identity = tuple(str(normalized.get(field, "")) for field in fields)
                result.setdefault(identity, set()).add(str(edge.get("metadata", "")))
        return result

    if not isinstance(left.get("lineage"), list) or not isinstance(right.get("lineage"), list):
        return {"status": "unavailable", "total": 0, "rows": [], "offset": max(0, offset)}
    before, after = edges(left), edges(right)
    added, removed = after.keys() - before.keys(), before.keys() - after.keys()
    changes = sorted([(edge, "newly observed") for edge in added]
                     + [(edge, "no longer observed") for edge in removed])
    start = max(0, offset)
    return {"status": "available", "total": len(changes), "offset": start,
            "newlyObserved": len(added), "noLongerObserved": len(removed),
            "unchanged": len(before.keys() & after.keys()),
            "rows": [{**dict(zip(fields, edge)), "metadata": ", ".join(sorted(
                after[edge] if change == "newly observed" else before[edge])), "change": change}
                     for edge, change in changes[start:start + max(0, limit)]]}


def compare_reports(before, after, trusted_keys=(), *, offset=0, limit=100, summary_only=False):
    for report in (before, after):
        result = verify(report, trusted_keys)
        if not result["valid"] or (trusted_keys and not result["trustedIssuer"]):
            raise ValueError("Both reports must have valid signatures from the expected issuer")
    if before["publicKey"] != after["publicKey"]:
        raise ValueError("Reports must have the same issuer key")
    left, right = before["payload"], after["payload"]
    keys = ("schema", "engine", "scope", "selection", "source", "selector", "options")
    changed = [key for key in keys if left.get(key) != right.get(key)]
    if changed or not left.get("engine"):
        detail = ", ".join(changed) or "engine unavailable"
        raise ValueError(f"Reports have different scope, engine, or analysis settings ({detail}). "
                         "Capture both runs with the same scope and settings.")
    if table_identities(left) is None or table_identities(left) != table_identities(right):
        raise ValueError("Reports have different or unavailable table identities. "
                         "Confirm the same Iceberg tables are included in both captures.")
    if any(payload.get("coverageIssues") or (payload.get("options") or {}).get("lifecycle_pending")
           for payload in (left, right)):
        raise ValueError("Reports with incomplete coverage cannot be compared. "
                         "Review coverage issues and pending lifecycle processing, then capture again.")
    if (left.get("capturedAt") and right.get("capturedAt")
            and datetime.fromisoformat(left["capturedAt"]) >= datetime.fromisoformat(right["capturedAt"])):
        raise ValueError("The later capture must be newer than the baseline capture")
    a, b = left["summary"], right["summary"]
    delta = {key: b[key] - a[key] for key in ("wastedBytes", "objects", "versions", "findings")
             if type(a.get(key)) is int and type(b.get(key)) is int}
    cost_status = "unavailable"
    if a.get("unpricedBytes") or b.get("unpricedBytes"):
        cost_status = "partial_pricing"
    else:
        try:
            old_cost, new_cost = Decimal(a["monthlyUsd"]), Decimal(b["monthlyUsd"])
            if old_cost.is_finite() and new_cost.is_finite():
                delta["monthlyUsd"] = format(new_cost - old_cost, ".8f")
                cost_status = "comparable"
        except (KeyError, InvalidOperation, TypeError, ValueError):
            pass
    summary = {"before": before["fingerprint"], "after": after["fingerprint"], "delta": delta,
               "costComparison": {"status": cost_status, "beforeUnpricedBytes": a.get("unpricedBytes", 0),
                                  "afterUnpricedBytes": b.get("unpricedBytes", 0)},
               "note": "Changes are observations, not proof of deletion or realized savings."}
    if summary_only:
        return summary
    return {**summary,
            "policyChanges": policy_changes(left, right),
            "storageClassChanges": class_changes(left, right),
            "lineageChanges": lineage_changes(left, right, limit=limit, offset=offset),
            "findingChanges": finding_changes(left, right, limit=limit, offset=offset),
            "proofChanges": proof_changes(left, right, limit=limit, offset=offset)}
