import base64
import hashlib
import json
import sys
from copy import deepcopy
from datetime import UTC, datetime

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from iceberg_ledger import cli
from iceberg_ledger.signing import sign, verify_review_packet


def _packet():
    key = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
    report = sign({"verdict": "review", "coverageIssues": []}, key, datetime(2026, 12, 15, 12, tzinfo=UTC))
    fingerprint = report["fingerprint"]
    return key, {
        "schema_version": "1.0",
        "generated_at": "2026-12-15T12:05:00+00:00",
        "report": report,
        "review": {
            "case": {"status": "approved", "report_fingerprint": fingerprint},
            "events": [{"event_type": "approved", "report_fingerprint": fingerprint, "note": "Checked scope"}],
        },
    }


def test_review_packet_checks_report_and_fingerprint_links():
    key, packet = _packet()

    result = verify_review_packet(packet, [key.public_key().public_bytes_raw()])

    assert result["valid"] is True
    assert result["trustedIssuer"] is True
    assert result["issuerKeySha256"] == hashlib.sha256(key.public_key().public_bytes_raw()).hexdigest()
    assert result["reportSignatureValid"] is True
    assert result["reviewPacketConsistent"] is True
    assert result["reviewCaseStatus"] == "approved"
    assert result["reviewEventCount"] == 1
    assert result["reviewHistoryAuthenticated"] is False
    assert result["trustedReviewHistory"] is False


def test_review_packet_does_not_claim_that_mutable_review_notes_are_signed():
    _, packet = _packet()
    packet["review"]["events"][0]["note"] = "Text changed after export"

    result = verify_review_packet(packet)

    assert result["valid"] is True
    assert result["reviewHistoryAuthenticated"] is False
    assert "not cryptographically signed" in result["reviewHistoryNotice"]


def test_signed_review_packet_detects_changed_notes_and_decisions():
    key, packet = _packet()
    packet["schema_version"] = "1.1"
    authentication = sign(packet, key)
    authentication.pop("payload")
    packet["authentication"] = authentication
    result = verify_review_packet(packet, [key.public_key().public_bytes_raw()])
    assert result["valid"] and result["packetSignatureValid"] and result["packetTrustedIssuer"]
    assert result["sameIssuerKey"] is True
    assert result["reviewHistoryAuthenticated"] is True
    assert result["trustedReviewHistory"] is True
    assert verify_review_packet(packet)["trustedReviewHistory"] is False
    packet["review"]["events"][0]["note"] = "Changed after export"
    assert verify_review_packet(packet)["valid"] is False


def test_packet_reports_distinct_signing_keys():
    _, packet = _packet()
    other = Ed25519PrivateKey.from_private_bytes(bytes(reversed(range(32))))
    packet["schema_version"] = "1.1"
    authentication = sign(packet, other)
    authentication.pop("payload")
    packet["authentication"] = authentication
    result = verify_review_packet(packet)
    assert result["valid"] is True
    assert result["sameIssuerKey"] is False
    assert result["packetKeySha256"] == hashlib.sha256(other.public_key().public_bytes_raw()).hexdigest()
    assert result["packetKeySha256"] != result["issuerKeySha256"]
    assert result["trustedReviewHistory"] is False
    assert result["trustedIssuer"] is False and result["packetTrustedIssuer"] is False


def test_review_packet_rejects_case_or_event_fingerprint_mismatch():
    _, packet = _packet()
    packet["review"]["events"][0]["report_fingerprint"] = "f" * 64

    result = verify_review_packet(packet)

    assert result["valid"] is False
    assert result["reportSignatureValid"] is True
    assert result["reviewPacketConsistent"] is False


def test_review_packet_rejects_a_tampered_signed_report():
    _, packet = _packet()
    packet = deepcopy(packet)
    packet["report"]["payload"]["verdict"] = "clear"

    result = verify_review_packet(packet)

    assert result["valid"] is False
    assert result["reportSignatureValid"] is False


def test_review_packet_rejects_unsupported_event_types():
    _, packet = _packet()
    packet["review"]["events"][0]["event_type"] = "made_up_decision"

    result = verify_review_packet(packet)

    assert result["valid"] is False
    assert result["reportSignatureValid"] is True


def test_cli_verify_accepts_review_packet_offline(tmp_path, monkeypatch, capsys):
    _, packet = _packet()
    path = tmp_path / "review.json"
    path.write_text(json.dumps(packet), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["iceberg-ledger", "verify", str(path)])

    assert cli.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["valid"] is True
    assert result["reviewHistoryAuthenticated"] is False


def test_cli_can_require_signed_history_and_pin_both_issuers(tmp_path, monkeypatch, capsys):
    key, packet = _packet()
    path = tmp_path / "review.json"
    public = base64.b64encode(key.public_key().public_bytes_raw()).decode()
    monkeypatch.setattr(sys, "argv", ["iceberg-ledger", "verify", str(path), "--require-signed-review",
                                     "--trusted-key", public])
    path.write_text(json.dumps(packet), encoding="utf-8")
    assert cli.main() == 1
    capsys.readouterr()
    packet["schema_version"] = "1.1"
    authentication = sign(packet, key)
    authentication.pop("payload")
    packet["authentication"] = authentication
    path.write_text(json.dumps(packet), encoding="utf-8")
    assert cli.main() == 0
    capsys.readouterr()
    other = Ed25519PrivateKey.from_private_bytes(bytes(reversed(range(32))))
    unsigned = {k: v for k, v in packet.items() if k != "authentication"}
    authentication = sign(unsigned, other)
    authentication.pop("payload")
    packet["authentication"] = authentication
    path.write_text(json.dumps(packet), encoding="utf-8")
    assert cli.main() == 1

