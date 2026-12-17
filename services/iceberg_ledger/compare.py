"""Compare independently signed evidence without inferring cleanup or savings."""
from decimal import Decimal, InvalidOperation

from .signing import verify


def compare_reports(before, after, trusted_keys=()):
    for report in (before, after):
        result = verify(report, trusted_keys)
        if not result["valid"] or (trusted_keys and not result["trustedIssuer"]):
            raise ValueError("Both reports must have valid signatures from the expected issuer")
    if before["publicKey"] != after["publicKey"]:
        raise ValueError("Reports must have the same issuer key")
    left, right = before["payload"], after["payload"]
    keys = ("schema", "engine", "scope", "selection", "source", "selector", "options")
    if any(left.get(key) != right.get(key) for key in keys) or not left.get("engine"):
        raise ValueError("Reports have different scope, engine, or analysis settings")
    if left.get("coverageIssues") or right.get("coverageIssues"):
        raise ValueError("Reports with incomplete coverage cannot be compared")
    a, b = left["summary"], right["summary"]
    delta = {key: b[key] - a[key] for key in ("wastedBytes", "objects", "versions", "findings")
             if type(a.get(key)) is int and type(b.get(key)) is int}
    if not a.get("unpricedBytes") and not b.get("unpricedBytes"):
        try:
            delta["monthlyUsd"] = format(Decimal(b["monthlyUsd"]) - Decimal(a["monthlyUsd"]), ".8f")
        except (KeyError, InvalidOperation, TypeError, ValueError):
            pass
    return {"before": before["fingerprint"], "after": after["fingerprint"], "delta": delta,
            "note": "Changes are observations, not proof of deletion or realized savings."}
