import base64
import json
import sys

from iceberg_ledger import cli
from iceberg_ledger.signing import key_from_env, sign


def test_triage_requires_trusted_signature(tmp_path, monkeypatch, capsys):
    key = key_from_env()
    public = base64.b64encode(key.public_key().public_bytes_raw()).decode()
    report = sign({"capturedAt": "today", "findings": []}, key)
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["iceberg-ledger", "triage", str(path), "--trusted-key", public])
    assert cli.main() == 0
    assert "No findings" in capsys.readouterr().out
    report["payload"]["findings"].append({"path": "tampered"})
    path.write_text(json.dumps(report), encoding="utf-8")
    assert cli.main() == 2
    assert "valid signature" in capsys.readouterr().err
