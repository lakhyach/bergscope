import pytest
from iceberg_ledger.compare import compare_reports, finding_changes, lineage_changes, proof_changes
from iceberg_ledger.exports import lineage_comparison_csv, proof_comparison_csv
from iceberg_ledger.signing import key_from_env, sign


def test_lineage_comparison_preserves_reference_context_and_pages():
    edge = {"table": "catalog.db.table", "snapshot": "1", "kind": "data",
            "via": "manifest", "metadata": "metadata.json", "path": "s3://bucket/file"}
    later = {**edge, "snapshot": "2"}
    result = lineage_changes({"lineage": [edge, edge]}, {"lineage": [later]}, limit=1)
    assert (result["total"], result["newlyObserved"], result["noLongerObserved"]) == (2, 1, 1)
    assert len(result["rows"]) == 1
    assert lineage_changes({"lineage": [edge]}, {"lineage": [later]}, offset=1)["rows"] != result["rows"]
    assert lineage_changes({}, {"lineage": []})["status"] == "unavailable"
    rewritten = {**edge, "metadata": "new-metadata.json"}
    stable = lineage_changes({"lineage": [edge]}, {"lineage": [rewritten]})
    assert stable["total"] == 0 and stable["unchanged"] == 1
    manifest = {**edge, "kind": "manifest-list", "via": "old-root"}
    assert lineage_changes({"lineage": [manifest]}, {"lineage": [
        {**manifest, "via": "new-root", "metadata": "new-root"}]})["total"] == 0
    csv = lineage_comparison_csv({"before": "a", "after": "b", "lineageChanges": result})
    assert "baseline_fingerprint" in csv and "s3://bucket/file" in csv


def test_compare_validates_signatures_and_scope():
    key = key_from_env()
    payload = {"engine": "0.1.2", "scope": {"bucket": "lake", "prefix": "prod/"}, "coverageIssues": [],
               "policy": {"catalog.ns.table": {"tableUuid": "one"}},
               "summary": {"wastedBytes": 10, "monthlyUsd": "1.00"}}
    before = sign(payload, key)
    after = sign({**payload, "summary": {"wastedBytes": 15, "monthlyUsd": "2.00"}}, key)
    trusted = [key.public_key().public_bytes_raw()]
    assert compare_reports(before, after, trusted)["delta"] == {"wastedBytes": 5, "monthlyUsd": "1.00000000"}
    with pytest.raises(ValueError, match=r"different scope.*\(engine\).*same scope"):
        compare_reports(before, sign({**payload, "engine": "other"}, key), trusted)
    with pytest.raises(ValueError, match="signatures"):
        compare_reports(before, {**after, "fingerprint": "0" * 64}, trusted)
    with pytest.raises(ValueError, match="incomplete coverage"):
        compare_reports(before, sign({**payload, "coverageIssues": ["denied"]}, key), trusted)
    with pytest.raises(ValueError, match="table identities"):
        compare_reports(before, sign({**payload, "policy": {"catalog.ns.table": {"tableUuid": "two"}}}, key), trusted)


def test_compare_omits_partial_cost_delta():
    key = key_from_env()
    payload = {"engine": "0.1.2", "coverageIssues": [], "policy": {"table": {"tableUuid": "one"}},
               "summary": {"wastedBytes": 10, "monthlyUsd": "1", "unpricedBytes": 5}}
    report = sign(payload, key)
    result = compare_reports(report, report, [key.public_key().public_bytes_raw()])
    assert "monthlyUsd" not in result["delta"]
    assert result["costComparison"] == {"status": "partial_pricing", "beforeUnpricedBytes": 5, "afterUnpricedBytes": 5}


def test_compare_marks_missing_or_nonfinite_cost_unavailable():
    key = key_from_env()
    payload = {"engine": "0.1.2", "policy": {"table": {"tableUuid": "one"}},
               "summary": {"wastedBytes": 0, "monthlyUsd": "NaN"}}
    result = compare_reports(sign(payload, key), sign(payload, key))
    assert result["costComparison"]["status"] == "unavailable"
    assert "monthlyUsd" not in result["delta"]


def test_compare_rejects_pending_lifecycle_processing():
    key = key_from_env()
    payload = {"engine": "0.1.3", "coverageIssues": [], "options": {"lifecycle_pending": True},
               "policy": {"table": {"tableUuid": "one"}},
               "summary": {"wastedBytes": 10, "monthlyUsd": "1"}}
    report = sign(payload, key)
    with pytest.raises(ValueError, match="incomplete coverage"):
        compare_reports(report, report, [key.public_key().public_bytes_raw()])


def test_finding_changes_preserve_versions_and_do_not_claim_deletion():
    a = {"path": "s3://lake/p", "version": "1", "bytes": 10, "eligibleEstimate": True}
    b = {**a, "version": "2"}
    result = finding_changes({"findings": [a]}, {"findings": [b]}, limit=1)
    assert result["total"] == 2
    assert len(result["rows"]) == 1
    assert result["rows"][0]["change"] == "no longer reported"
    changed = finding_changes({"findings": [a]}, {"findings": [{**a, "eligibleEstimate": False}]})
    assert changed["rows"][0]["change"] == "changed finding"


def test_reason_changes_only_compare_when_both_engines_record_reasons():
    finding = {"path": "s3://lake/a", "version": "1", "bytes": 10, "eligibleEstimate": False}
    left = {"engine": "0.1.6", "findings": [{**finding, "eligibilityReasons": ["Safety window"]}]}
    right = {"engine": "0.1.6", "findings": [{**finding, "eligibilityReasons": ["Incomplete coverage"]}]}
    assert finding_changes(left, right)["rows"][0]["change"] == "changed finding"
    assert finding_changes({**left, "engine": "0.1.5"}, right)["total"] == 0


def test_finding_changes_prioritizes_candidate_byte_impact_and_counts_all():
    before = [{"path": "s3://lake/a", "version": "1", "bytes": 2, "eligibleEstimate": True}]
    after = [
        {"path": "s3://lake/b", "version": "1", "bytes": 100, "eligibleEstimate": True},
        {"path": "s3://lake/c", "version": "1", "bytes": 500, "eligibleEstimate": False},
    ]
    result = finding_changes({"findings": before}, {"findings": after}, limit=1)
    assert result["rows"][0]["path"] == "s3://lake/b"
    assert result["counts"] == {"new finding": 2, "no longer reported": 1, "changed finding": 0}
    assert result["total"] == 3


def test_finding_changes_pages_preserve_order_and_total():
    after = {"findings": [{"path": f"s3://lake/{i}", "version": "1", "bytes": i,
                           "eligibleEstimate": True} for i in range(5)]}
    first = finding_changes({}, after, limit=2)
    second = finding_changes({}, after, limit=2, offset=2)
    last = finding_changes({}, after, limit=2, offset=4)
    assert first["total"] == second["total"] == last["total"] == 5
    assert [row["after"]["bytes"] for row in first["rows"] + second["rows"] + last["rows"]] == [4, 3, 2, 1, 0]
    assert finding_changes({}, after, offset=99)["rows"] == []


def test_finding_changes_ranks_decreases_by_absolute_delta():
    old = {"path": "s3://lake/old", "version": "1", "bytes": 100, "eligibleEstimate": True}
    new = {"path": "s3://lake/new", "version": "1", "bytes": 20, "eligibleEstimate": True}
    rows = finding_changes({"findings": [old]}, {"findings": [new]})["rows"]
    assert [row["path"] for row in rows] == [old["path"], new["path"]]


def test_comparison_requires_newer_capture_when_timestamps_available():
    key = key_from_env()
    payload = {"engine": "0.1.3", "capturedAt": "2026-12-17T10:00:00+00:00", "coverageIssues": [],
               "policy": {"table": {"tableUuid": "one"}}, "summary": {"wastedBytes": 0, "monthlyUsd": "0"}}
    before = sign(payload, key)
    after = sign({**payload, "capturedAt": "2026-12-17T09:00:00+00:00"}, key)
    with pytest.raises(ValueError, match="newer"):
        compare_reports(before, after)


def test_target_changes_preserve_missing_targets_and_sanitize_csv():
    import csv
    from io import StringIO

    before = {"proof": [{"path": "=unsafe", "status": "Retained / Leaked", "reason": "Version observed"}]}
    after = {"proof": [{"path": "other", "status": "Inconclusive", "reason": "Incomplete"}]}
    changes = proof_changes(before, after, limit=1)
    assert changes["total"] == 2
    assert changes["unchanged"] == 0
    assert {tuple(row[key] for key in ("before", "after", "count")) for row in changes["transitions"]} == {
        ("Retained / Leaked", "Not requested", 1), ("Not requested", "Inconclusive", 1)}
    assert proof_changes(before, before)["unchanged"] == 1
    assert changes["rows"][0]["after"] is None
    assert proof_changes(before, after, offset=1)["rows"][0]["before"] is None
    all_changes = proof_changes(before, after)
    exported = proof_comparison_csv({"before": "a", "after": "b", "proofChanges": all_changes})
    rows = list(csv.DictReader(StringIO(exported)))
    assert rows[0]["path"] == "'=unsafe"
    assert rows[0]["after_status"] == "Not requested"
    assert rows[1]["before_status"] == "Not requested"


def test_unchanged_target_export_keeps_both_fingerprints():
    import csv
    from io import StringIO

    payload = {"proof": [{"path": "s3://lake/a", "status": "Verified Purged", "reason": "Scoped absence"}]}
    changes = proof_changes(payload, payload)
    exported = proof_comparison_csv({"before": "baseline", "after": "later", "proofChanges": changes})
    rows = list(csv.DictReader(StringIO(exported)))
    assert len(rows) == 1
    assert rows[0]["baseline_fingerprint"] == "baseline"
    assert rows[0]["later_fingerprint"] == "later"
    assert rows[0]["before_status"] == "No target changes"

def test_finding_changes_include_version_visibility_and_billable_bytes():
    before = {"path": "s3://bucket/file", "version": "v1", "bytes": 10,
              "billableBytes": 10, "latest": True}
    after = {**before, "billableBytes": 30, "latest": False}
    result = finding_changes({"findings": [before]}, {"findings": [after]})
    assert result["counts"]["changed finding"] == 1
    assert result["rows"][0]["before"]["latest"] is True
    assert result["rows"][0]["after"]["latest"] is False
    assert result["rows"][0]["after"]["billableBytes"] == 30

def test_class_changes_separates_unpriced_and_excluded_candidates():
    from iceberg_ledger.compare import class_changes

    before = {"findings": [
        {"storageClass": "STANDARD", "bytes": 100, "eligibleEstimate": True, "monthlyUsd": "1"},
        {"storageClass": "GLACIER", "bytes": 50, "eligibleEstimate": False}]}
    after = {"findings": [
        {"storageClass": "GLACIER", "bytes": 80, "eligibleEstimate": True, "monthlyUsd": None}]}
    rows = class_changes(before, after)
    assert rows[0] == {"storageClass": "STANDARD", "before": {"bytes": 100, "unpricedBytes": 0},
                       "after": {"bytes": 0, "unpricedBytes": 0}, "deltaBytes": -100}
    assert rows[1]["after"] == {"bytes": 80, "unpricedBytes": 80}

def test_policy_changes_tracks_removed_and_added_retention_settings():
    from iceberg_ledger.compare import policy_changes

    before = {"policy": {"table": {"properties": {"history.expire.min-snapshots-to-keep": "2"},
                                  "refs": {"audit": {"type": "tag"}}}}}
    after = {"policy": {"table": {"properties": {"history.expire.min-snapshots-to-keep": "5"},
                                 "refs": {}}}}
    rows = policy_changes(before, after)
    assert len(rows) == 2
    assert rows[0]["before"] == "2" and rows[0]["after"] == "5"
    assert rows[1]["beforePresent"] and not rows[1]["afterPresent"]
    assert policy_changes(before, before) == []
