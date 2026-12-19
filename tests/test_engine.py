from datetime import timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from fastavro import writer
from iceberg_ledger.bundle import Selection, read_bundle, write_bundle
from iceberg_ledger.demo import NOW, demo_bundle, fixture
from iceberg_ledger.engine import INCONCLUSIVE, RETAINED, VERIFIED, analyze
from iceberg_ledger.graph import iceberg_records
from iceberg_ledger.model import AnalysisOptions
from iceberg_ledger.signing import key_from_env, sign, verify


def test_inventory_rejects_versions_from_after_capture():
    _, inventory, _ = fixture("clean")
    data = inventory.model_dump()
    data["versions"][0]["modified"] = inventory.captured_at + timedelta(seconds=1)
    with pytest.raises(ValueError, match="later than the inventory capture"):
        type(inventory).model_validate(data)


def test_inventory_accepts_version_at_capture_time():
    _, inventory, _ = fixture("clean")
    data = inventory.model_dump()
    data["versions"][0]["modified"] = inventory.captured_at
    assert type(inventory).model_validate(data).versions[0].modified == inventory.captured_at


def test_summary_counts_same_named_tables_in_different_namespaces():
    index, inventory, resources = fixture("clean")
    root = index.roots[0]
    other = root.model_copy(update={"namespace": "another_namespace"})
    changed = index.model_copy(update={"roots": [*index.roots, other]})
    report = analyze(read_bundle(write_bundle(changed, inventory, resources)), AnalysisOptions())
    assert report["summary"]["tables"] == 2


def test_ambiguous_qualified_table_names_cannot_prove_deletion():
    index, inventory, resources = fixture("clean")
    root = index.roots[0]
    first = root.model_copy(update={"catalog": "a.b", "namespace": "c", "table": "d"})
    second = root.model_copy(update={"catalog": "a", "namespace": "b.c", "table": "d"})
    changed = index.model_copy(update={"roots": [first, second, *index.roots[1:]]})
    result = analyze(read_bundle(write_bundle(changed, inventory, resources)), AnalysisOptions())
    assert "Ambiguous qualified table identity" in result["coverageIssues"]
    assert result["summary"]["wastedBytes"] == 0
    assert result["verdict"] != VERIFIED


@pytest.mark.parametrize(("scenario", "status", "count"), [
    ("polaris", RETAINED, 3), ("versioning", RETAINED, 1), ("clean", VERIFIED, 0),
])
def test_sandbox_uses_avro_graph_and_versions(scenario, status, count):
    report = analyze(read_bundle(demo_bundle(scenario)), AnalysisOptions())
    assert report["verdict"] == status
    assert len(report["findings"]) == count
    assert report["summary"]["reachable"] == 6
    assert {entry["kind"] for entry in report["lineage"]} >= {"manifest-list", "data-manifest", "data-file"}


def test_versioning_storage_cost_is_exact():
    report = analyze(read_bundle(demo_bundle("versioning")), AnalysisOptions(rates={"STANDARD": Decimal(".025")}))
    assert report["summary"]["wastedBytes"] == 64_000_000_000
    assert report["summary"]["monthlyUsd"] == "1.49011612"
    assert report["findings"][0]["latest"] is False


def test_unpriced_candidates_are_excluded_from_estimated_cost():
    from iceberg_ledger.exports import estimate_notes

    report = analyze(read_bundle(demo_bundle("versioning")), AnalysisOptions(rates={}))
    assert report["summary"]["unpricedBytes"] == report["summary"]["wastedBytes"] == 64_000_000_000
    assert report["findings"][0]["monthlyUsd"] is None
    assert any("unavailable as a savings estimate" in note for note in estimate_notes(report))


def test_missing_manifest_blocks_verified_and_recovery():
    index, inventory, resources = fixture()
    resources.pop(next(uri for uri in resources if uri.endswith("snap-2-data.avro")))
    report = analyze(read_bundle(write_bundle(index, inventory, resources)), AnalysisOptions())
    assert report["coverageIssues"]
    assert report["summary"]["wastedBytes"] == 0
    assert report["verdict"] == RETAINED


def test_partial_inventory_cannot_prove_absence():
    index, inventory, resources = fixture("clean")
    inventory = inventory.model_copy(update={"coverage": "permission_denied"})
    result = analyze(read_bundle(write_bundle(index, inventory, resources)), AnalysisOptions())
    assert result["verdict"] == INCONCLUSIVE


def test_missing_referenced_object_blocks_recovery_and_absence_but_replays_previous_engine():
    index, inventory, resources = fixture("clean")
    missing = next(v for v in inventory.versions if v.key.endswith("part-00000.parquet"))
    inventory = inventory.model_copy(update={"versions": [v for v in inventory.versions if v != missing]})
    bundle = read_bundle(write_bundle(index, inventory, resources))
    current = analyze(bundle, AnalysisOptions())
    assert current["verdict"] == INCONCLUSIVE
    assert current["summary"]["wastedBytes"] == 0
    assert any("no current version" in issue for issue in current["coverageIssues"])
    assert current["summary"]["danglingReferences"] > 0
    previous = analyze(bundle, AnalysisOptions(), engine_version="0.1.2")
    assert not previous["coverageIssues"]
    assert previous["verdict"] == VERIFIED


def test_recent_candidate_requires_safety_window():
    index, inventory, resources = fixture("versioning")
    inventory = inventory.model_copy(update={"captured_at": NOW - timedelta(days=31)})
    result = analyze(read_bundle(write_bundle(index, inventory, resources)), AnalysisOptions())
    assert result["summary"]["wastedBytes"] == 0
    assert result["findings"][0]["eligibleEstimate"] is False
    assert "safety window" in result["findings"][0]["eligibilityReasons"][0]


def test_exclusion_reasons_are_signed_and_legacy_replay_is_unchanged():
    bundle = read_bundle(demo_bundle("versioning"))
    options = AnalysisOptions(lifecycle_pending=True)
    current = analyze(bundle, options)
    assert current["engine"] == "0.1.6"
    assert "Lifecycle processing is pending" in current["findings"][0]["eligibilityReasons"]
    assert not current["findings"][0]["eligibleEstimate"]
    from iceberg_ledger.exports import triage_csv

    assert "Lifecycle processing is pending" in triage_csv({"payload": current, "fingerprint": "test"})
    previous = analyze(bundle, options, engine_version="0.1.5")
    assert "eligibilityReasons" not in previous["findings"][0]


def test_pending_lifecycle_excludes_recovery_and_preserves_legacy_replay():
    bundle = read_bundle(demo_bundle("versioning"))
    options = AnalysisOptions(lifecycle_pending=True)
    current = analyze(bundle, options)
    assert current["summary"]["wastedBytes"] == 0
    assert "Lifecycle processing is pending" in current["coverageIssues"]
    assert current["findings"][0]["eligibleEstimate"] is False
    legacy = analyze(bundle, options, engine_version="0.1.0")
    assert legacy["summary"]["wastedBytes"] == 64_000_000_000
    previous = analyze(bundle, options, engine_version="0.1.1")
    assert previous["summary"]["wastedBytes"] == 0
    assert "Lifecycle processing is pending" not in previous["coverageIssues"]


def test_partition_selection_replays_baseline():
    index, inventory, resources = fixture("clean")
    narrowed = index.model_copy(update={"targets": [], "selection": Selection(partition={"day": "2026-10-01"})})
    result = analyze(read_bundle(write_bundle(narrowed, inventory, resources)), AnalysisOptions())
    assert result["verdict"] == VERIFIED
    assert len(result["proof"]) == 2


def test_incomplete_or_unmatched_selection_is_inconclusive():
    index, inventory, resources = fixture("clean")
    narrowed = index.model_copy(update={"targets": [], "selection": Selection(partition={"unknown": "x"})})
    result = analyze(read_bundle(write_bundle(narrowed, inventory, resources)), AnalysisOptions())
    assert result["verdict"] == INCONCLUSIVE


def test_baseline_selector_rejects_ambiguous_unqualified_tables():
    index, inventory, resources = fixture("clean")
    baseline = next(root for root in index.roots if root.baseline)
    other = baseline.model_copy(update={"namespace": "other"})
    narrowed = index.model_copy(update={"roots": [*index.roots, other], "targets": [],
                                        "selection": Selection(table=baseline.table)})
    bundle = read_bundle(write_bundle(narrowed, inventory, resources))
    current = analyze(bundle, AnalysisOptions())
    assert current["verdict"] == INCONCLUSIVE
    assert any("ambiguous or missing" in issue for issue in current["coverageIssues"])
    assert current["summary"]["wastedBytes"] == 0
    legacy = analyze(bundle, AnalysisOptions(), engine_version="0.1.4")
    assert not any("ambiguous or missing" in issue for issue in legacy["coverageIssues"])


def test_qualified_baseline_selector_resolves_one_namespace():
    index, inventory, resources = fixture("clean")
    baseline = next(root for root in index.roots if root.baseline)
    other = baseline.model_copy(update={"namespace": "other"})
    qualified = f"{baseline.catalog}.{baseline.namespace}.{baseline.table}"
    narrowed = index.model_copy(update={"roots": [*index.roots, other], "targets": [],
                                        "selection": Selection(table=qualified, partition={"day": "2026-10-01"})})
    result = analyze(read_bundle(write_bundle(narrowed, inventory, resources)), AnalysisOptions())
    assert result["verdict"] == VERIFIED
    assert len(result["proof"]) == 2


def test_retained_tag_protects_historical_files():
    import json
    index, inventory, resources = fixture()
    before = json.loads(resources[index.roots[1].metadata])
    current = json.loads(resources[index.roots[0].metadata])
    current["snapshots"] = before["snapshots"] + current["snapshots"]
    current["refs"]["legal-hold"] = {"type": "tag", "snapshot-id": 1}
    resources[index.roots[0].metadata] = json.dumps(current).encode()
    report = analyze(read_bundle(write_bundle(index, inventory, resources)), AnalysisOptions())
    assert report["summary"]["wastedBytes"] == 0
    assert report["verdict"] == RETAINED


def test_signature_commits_to_timestamp_and_body():
    key = key_from_env()
    report = sign({"value": "unaltered"}, key, issued_at=NOW)
    assert verify(report, [key.public_key().public_bytes_raw()])["trustedIssuer"]
    assert verify(report)["valid"] and not verify(report)["trustedIssuer"]
    tampered = {**report, "issuedAt": (NOW + timedelta(seconds=1)).isoformat()}
    assert not verify(tampered)["valid"]
    report["payload"]["value"] = "changed"
    assert not verify(report)["valid"]


@pytest.mark.parametrize("codec", ["null", "deflate", "snappy", "zstandard"])
def test_supported_manifest_codecs(codec):
    file = BytesIO()
    writer(file, {"name": "record", "type": "record", "fields": [{"name": "content", "type": "int"}]},
           [{"content": 0}, {"content": 1}], codec=codec)
    assert list(iceberg_records(file.getvalue())) == [{"content": 0}, {"content": 1}]
