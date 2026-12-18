import csv
from io import StringIO

from iceberg_ledger.exports import (
    comparison_csv,
    estimate_breakdown,
    estimate_notes,
    findings_csv,
    html_workpaper,
    pdf_workpaper,
)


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


def test_unchanged_comparison_csv_preserves_both_fingerprints():
    comparison = {"before": "baseline", "after": "later", "findingChanges": {"rows": []}}
    rows = list(csv.DictReader(StringIO(comparison_csv(comparison))))
    assert len(rows) == 1
    assert rows[0]["baseline_fingerprint"] == "baseline"
    assert rows[0]["later_fingerprint"] == "later"
    assert rows[0]["change"] == "no finding changes"
    assert None not in rows[0]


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
