import csv
import json
from io import StringIO

from iceberg_ledger.exports import (
    comparison_csv,
    estimate_breakdown,
    estimate_notes,
    findings_csv,
    html_workpaper,
    lineage_csv,
    pdf_workpaper,
    triage_csv,
)


def test_lineage_csv_filters_exact_paths_and_preserves_provenance():
    edge = {"table": "=formula", "snapshot": "42", "kind": "data-file",
            "via": "manifest", "metadata": "root", "path": "s3://lake/a"}
    report = {"fingerprint": "signed", "payload": {"capturedAt": "today", "lineage": [
        edge, {**edge, "path": "s3://lake/ab"}]}}
    rows = list(csv.DictReader(StringIO(lineage_csv(report, "s3://lake/a"))))
    assert len(rows) == 1
    assert rows[0]["table"] == "'=formula"
    assert rows[0]["report_fingerprint"] == "signed"
    assert rows[0]["via"] == "manifest"
    assert list(csv.DictReader(StringIO(lineage_csv(report, "missing")))) == []


def test_workpapers_explain_unpriced_storage_and_pending_lifecycle():
    payload = {"summary": {"wastedBytes": 0, "monthlyUsd": "0.00", "unpricedBytes": 42,
                           "findings": 0, "proofTargets": 0},
               "options": {"minimum_age_hours": 48, "lifecycle_pending": True},
               "scope": {"bucket": "lake", "prefix": "prod/"}, "selector": "workspace",
               "source": "Live AWS", "capturedAt": "today", "verdict": "Inconclusive",
               "coverageIssues": ["Permission gap"], "proof": [], "findings": []}
    report = {"payload": payload, "issuedAt": "today", "fingerprint": "abc"}
    notes = estimate_notes(payload)
    assert any("42 candidate bytes" in note for note in notes)
    assert any("48-hour" in note for note in notes)
    assert any("pending" in note for note in notes)
    assert "Estimate assumptions" in html_workpaper(report)
    assert pdf_workpaper(report).startswith(b"%PDF")


def test_estimate_notes_identify_minimum_duration_without_assuming_class_age():
    payload = {"summary": {}, "findings": [
        {"storageClass": "GLACIER", "eligibleEstimate": True},
        {"storageClass": "DEEP_ARCHIVE", "eligibleEstimate": True},
        {"storageClass": "STANDARD_IA", "eligibleEstimate": False},
    ]}
    notes = estimate_notes(payload)
    assert any("GLACIER" in note and "90 days" in note for note in notes)
    assert any("DEEP_ARCHIVE" in note and "180 days" in note for note in notes)
    assert not any("STANDARD_IA" in note for note in notes)
    assert any("not established" in note for note in notes)


def test_findings_csv_escapes_spreadsheet_formulas_and_preserves_fingerprint():
    report = {"fingerprint": "abc", "payload": {"findings": [
        {"path": "s3://lake/a,b", "version": "=1+1", "bytes": 42, "category": "orphan",
         "eligibleEstimate": True, "monthlyUsd": None},
    ]}}
    rows = list(csv.DictReader(StringIO(findings_csv(report))))
    assert rows[0]["report_fingerprint"] == "abc"
    assert rows[0]["path"] == "s3://lake/a,b"
    assert rows[0]["version"] == "'=1+1"
    assert rows[0]["monthly_usd"] == ""
    assert rows[0]["eligibility_reasons_json"] == ""


def test_findings_csv_preserves_signed_exclusion_reasons():
    finding = {"path": "s3://lake/key", "version": "v1", "bytes": 42, "category": "retained-version",
               "eligibleEstimate": False, "eligibilityReasons": ["Capture coverage is incomplete", "Safety window"]}
    report = {"fingerprint": "signed", "payload": {"findings": [finding, {**finding, "eligibilityReasons": []}]}}
    rows = list(csv.DictReader(StringIO(findings_csv(report))))
    assert json.loads(rows[0]["eligibility_reasons_json"]) == finding["eligibilityReasons"]
    assert json.loads(rows[1]["eligibility_reasons_json"]) == []


def test_unchanged_comparison_csv_preserves_both_fingerprints():
    comparison = {"before": "baseline", "after": "later", "findingChanges": {"rows": []}}
    rows = list(csv.DictReader(StringIO(comparison_csv(comparison))))
    assert len(rows) == 1
    assert rows[0]["baseline_fingerprint"] == "baseline"
    assert rows[0]["later_fingerprint"] == "later"
    assert rows[0]["change"] == "no finding changes"
    assert None not in rows[0]


def test_empty_comparison_exports_preserve_provenance():
    from iceberg_ledger.exports import class_comparison_csv, lineage_comparison_csv, policy_comparison_csv

    comparison = {"before": "baseline", "after": "later", "storageClassChanges": [],
                  "policyChanges": [], "lineageChanges": {"rows": []}}
    for export in (class_comparison_csv, lineage_comparison_csv, policy_comparison_csv):
        row = next(csv.DictReader(StringIO(export(comparison))))
        assert row["baseline_fingerprint"] == "baseline"
        assert row["later_fingerprint"] == "later"


def test_triage_prioritizes_priced_candidates_without_exposing_excluded_costs():
    report = {"fingerprint": "signed", "payload": {"capturedAt": "today", "findings": [
        {"path": "excluded", "version": "1", "bytes": 999, "eligibleEstimate": False, "monthlyUsd": "99"},
        {"path": "unpriced", "version": "2", "bytes": 500, "eligibleEstimate": True, "monthlyUsd": None},
        {"path": "=formula", "version": "3", "bytes": 10, "eligibleEstimate": True, "monthlyUsd": "2"},
        {"path": "larger", "version": "4", "bytes": 100, "eligibleEstimate": True, "monthlyUsd": "1"},
    ]}}
    for finding in report["payload"]["findings"]:
        finding["category"] = "unreferenced-file"
    rows = list(csv.DictReader(StringIO(triage_csv(report))))
    assert [row["path"] for row in rows] == ["'=formula", "larger", "unpriced", "excluded"]
    assert [row["review_priority"] for row in rows] == [
        "Priced candidate", "Priced candidate", "Unpriced candidate", "Excluded"]
    assert rows[-1]["monthly_usd"] == ""
    assert all(row["report_fingerprint"] == "signed" for row in rows)


def test_empty_triage_preserves_report_provenance():
    rows = list(csv.DictReader(StringIO(triage_csv({
        "fingerprint": "signed", "payload": {"capturedAt": "today", "findings": []},
    }))))
    assert rows[0]["report_fingerprint"] == "signed"
    assert rows[0]["review_priority"] == "No findings"
    assert "coverage" in rows[0]["review_action"]


def test_cost_breakdown_separates_unpriced_and_excluded_findings():
    payload = {"findings": [
        {"storageClass": "STANDARD", "bytes": 10, "billableBytes": 10, "monthlyUsd": "0.125", "eligibleEstimate": True},
        {"storageClass": "GLACIER", "bytes": 20, "billableBytes": 30, "monthlyUsd": None, "eligibleEstimate": True},
        {"storageClass": "STANDARD", "bytes": 100, "monthlyUsd": "9", "eligibleEstimate": False},
    ]}
    rows = {row["storageClass"]: row for row in estimate_breakdown(payload)}
    assert rows["STANDARD"]["usd"] == "0.12500000"
    assert rows["STANDARD"]["bytes"] == 10
    assert rows["GLACIER"]["unpriced"] == 20
    assert rows["GLACIER"]["billable"] == 30

def test_comparison_csv_includes_version_visibility_and_billable_size():
    comparison = {"before": "a", "after": "b", "findingChanges": {"rows": [{
        "change": "changed finding", "path": "s3://bucket/key", "version": "v1",
        "before": {"latest": True, "billableBytes": 10},
        "after": {"latest": False, "billableBytes": 30}}]}}
    row = next(csv.DictReader(StringIO(comparison_csv(comparison))))
    assert row["before_latest"] == "True"
    assert row["after_latest"] == "False"
    assert row["after_billable_bytes"] == "30"

def test_class_comparison_csv_preserves_scope_and_neutralizes_formula():
    from iceberg_ledger.exports import class_comparison_csv

    result = {"before": "a", "after": "b", "storageClassChanges": [
        {"storageClass": "=unsafe", "before": {"bytes": 5, "unpricedBytes": 0},
         "after": {"bytes": 9, "unpricedBytes": 9}, "deltaBytes": 4}]}
    row = next(csv.DictReader(StringIO(class_comparison_csv(result))))
    assert row["storage_class"] == "'=unsafe"
    assert row["baseline_fingerprint"] == "a"
    assert row["later_fingerprint"] == "b"
    assert row["delta_bytes"] == "4"
    assert row["after_unpriced_bytes"] == "9"

def test_policy_comparison_csv_distinguishes_unset_and_escapes_cells():
    from iceberg_ledger.exports import policy_comparison_csv

    comparison = {"before": "a", "after": "b", "policyChanges": [
        {"table": "=table", "section": "refs", "name": "audit", "beforePresent": True,
         "afterPresent": False, "before": {"type": "tag"}, "after": None}]}
    row = next(csv.DictReader(StringIO(policy_comparison_csv(comparison))))
    assert row["table"] == "'=table"
    assert row["before_value"] == '{"type": "tag"}'
    assert row["after_value"] == ""
    assert row["after_present"] == "False"
