import base64
import json
import sys

import pytest
from iceberg_ledger import cli
from iceberg_ledger.signing import key_from_env, sign


def test_compare_cli_exports_complete_proof_changes(tmp_path, monkeypatch, capsys):
    key = key_from_env()
    payload = {"engine": "0.1.4", "scope": {"bucket": "lake", "prefix": "prod/"},
               "policy": {"table": {"tableUuid": "one"}}, "coverageIssues": [],
               "summary": {"wastedBytes": 0, "monthlyUsd": "0"},
               "proof": [{"path": "s3://lake/prod/a", "status": "Retained / Leaked", "reason": "Observed"}]}
    before, after = tmp_path / "before.json", tmp_path / "after.json"
    before.write_text(json.dumps(sign(payload, key)), encoding="utf-8")
    after.write_text(json.dumps(sign({**payload, "proof": [{"path": "s3://lake/prod/a",
        "status": "Verified Purged", "reason": "Absent within scope"}]}, key)), encoding="utf-8")
    public = base64.b64encode(key.public_key().public_bytes_raw()).decode()
    monkeypatch.setattr(sys, "argv", ["iceberg-ledger", "compare", str(before), str(after),
        "--trusted-key", public, "--format", "proof-csv"])
    assert cli.main() == 0
    output = capsys.readouterr().out
    assert "before_status,after_status" in output
    assert "Retained / Leaked,Verified Purged" in output
    monkeypatch.setattr(sys, "argv", ["iceberg-ledger", "compare", str(before), str(after),
        "--trusted-key", public, "--offset", "1", "--format", "proof-csv"])
    assert cli.main() == 2
    assert "pagination applies to JSON only" in capsys.readouterr().err


@pytest.mark.parametrize(("format", "header"), [
    ("class-csv", "storage_class"), ("policy-csv", "setting"), ("lineage-csv", "change"),
])
def test_compare_cli_exports_full_provenance(format, header, tmp_path, monkeypatch, capsys):
    key = key_from_env()
    payload = {"engine": "0.1.6", "scope": {"bucket": "lake", "prefix": "prod/"},
               "policy": {"table": {"tableUuid": "one", "properties": {}, "refs": {}}},
               "coverageIssues": [], "summary": {"wastedBytes": 0, "monthlyUsd": "0"},
               "proof": [], "findings": [], "lineage": []}
    before, after = tmp_path / "before.json", tmp_path / "after.json"
    for path in (before, after):
        path.write_text(json.dumps(sign(payload, key)), encoding="utf-8")
    public = base64.b64encode(key.public_key().public_bytes_raw()).decode()
    monkeypatch.setattr(sys, "argv", ["iceberg-ledger", "compare", str(before), str(after),
        "--trusted-key", public, "--format", format])
    assert cli.main() == 0
    output = capsys.readouterr().out
    assert header in output and "baseline_fingerprint" in output and "later_fingerprint" in output
