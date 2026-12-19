import base64
import hashlib
import hmac
import json
import os
from datetime import UTC, datetime

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def key_from_env() -> Ed25519PrivateKey:
    value = os.environ.get("REPORT_SIGNING_KEY")
    if value:
        return Ed25519PrivateKey.from_private_bytes(base64.b64decode(value, validate=True))
    if os.environ.get("APP_ENV") == "production":
        raise RuntimeError("Production requires a persistent REPORT_SIGNING_KEY")
    # Only local development and the synthetic sandbox may use the published demo key.
    return Ed25519PrivateKey.from_private_bytes(hashlib.sha256(b"iceberg-ledger-demo-key").digest())


def sign(payload, key: Ed25519PrivateKey, issued_at=None):
    statement = {"payload": payload, "issuedAt": (issued_at or datetime.now(UTC)).isoformat()}
    fingerprint = hashlib.sha256(canonical(statement)).digest()
    return {
        **statement,
        "fingerprint": fingerprint.hex(),
        "signature": encode(key.sign(fingerprint)),
        "publicKey": encode(key.public_key().public_bytes_raw()),
        "algorithm": "SHA-256 + Ed25519",
    }


def verify(report: dict, trusted_keys=()) -> dict:
    try:
        if report["algorithm"] != "SHA-256 + Ed25519":
            raise ValueError("Unsupported algorithm")
        if set(report) != {"payload", "issuedAt", "fingerprint", "signature", "publicKey", "algorithm"}:
            raise ValueError("Unexpected envelope fields")
        fingerprint = hashlib.sha256(canonical({"payload": report["payload"], "issuedAt": report["issuedAt"]})).digest()
        if not hmac.compare_digest(fingerprint.hex(), report["fingerprint"]):
            raise ValueError("Report fingerprint does not match the contents")
        issued = datetime.fromisoformat(report["issuedAt"])
        if issued.utcoffset() is None:
            raise ValueError("Timestamp must include a timezone")
        raw_key = base64.b64decode(report["publicKey"], validate=True)
        key = Ed25519PublicKey.from_public_bytes(raw_key)
        key.verify(base64.b64decode(report["signature"], validate=True), fingerprint)
        return {"valid": True, "trustedIssuer": raw_key in trusted_keys,
                "issuerKeySha256": hashlib.sha256(raw_key).hexdigest(),
                "fingerprint": fingerprint.hex(), "issuedAt": report["issuedAt"]}
    except (KeyError, TypeError, ValueError, InvalidSignature, RecursionError, OverflowError):
        return {"valid": False, "trustedIssuer": False}


def verify_review_packet(packet: dict, trusted_keys=()) -> dict:
    """Verify report links and, for v1.1, the exported history signature."""
    result = {
        "valid": False,
        "trustedIssuer": False,
        "reviewPacket": True,
        "reviewPacketConsistent": False,
        "reviewHistoryAuthenticated": False,
        "trustedReviewHistory": False,
        "reviewHistoryNotice": (
            "Review decisions, notes, actors, and event times are not cryptographically signed "
            "and may have changed after export. Verify them with the workspace that issued this packet."
        ),
    }
    try:
        if not isinstance(packet, dict):
            raise TypeError("Unexpected review packet fields")
        version = packet.get("schema_version")
        expected = {"schema_version", "generated_at", "report", "review"}
        if version == "1.1":
            expected.add("authentication")
        if set(packet) != expected or version not in {"1.0", "1.1"}:
            raise ValueError("Unsupported review packet schema")
        if version == "1.1":
            authentication = packet["authentication"]
            if not isinstance(authentication, dict) or "payload" in authentication:
                raise ValueError("Invalid packet authentication")
            signed = {**authentication, "payload": {k: v for k, v in packet.items() if k != "authentication"}}
            packet_result = verify(signed, trusted_keys)
            result["packetSignatureValid"] = packet_result["valid"]
            result["packetTrustedIssuer"] = packet_result["trustedIssuer"]
            if packet_result.get("issuerKeySha256"):
                result["packetKeySha256"] = packet_result["issuerKeySha256"]
            result["sameIssuerKey"] = (isinstance(packet["report"], dict)
                                       and authentication.get("publicKey") == packet["report"].get("publicKey"))
            if not packet_result["valid"]:
                return result
            result["reviewHistoryAuthenticated"] = True
            result["reviewHistoryNotice"] = (
                "The issuing key signed the exported review history. Trust the history only if "
                "the packet issuer is independently trusted."
            )
        generated_at = datetime.fromisoformat(packet["generated_at"])
        if generated_at.utcoffset() is None:
            raise ValueError("Packet generation time must include a timezone")

        report_result = verify(packet["report"], trusted_keys)
        result.update({key: report_result[key] for key in ("trustedIssuer", "fingerprint", "issuedAt", "issuerKeySha256")
                       if key in report_result})
        result["reportSignatureValid"] = bool(report_result["valid"])
        if not report_result["valid"]:
            return result

        review = packet["review"]
        if not isinstance(review, dict) or set(review) != {"case", "events"}:
            raise ValueError("Invalid review section")
        case = review["case"]
        events = review["events"]
        if not isinstance(case, dict) or case.get("status") not in {
            "pending", "approved", "rejected", "more_evidence",
        }:
            raise ValueError("Invalid review case")
        if case.get("report_fingerprint") != report_result["fingerprint"]:
            raise ValueError("Review case fingerprint does not match the signed report")
        if not isinstance(events, list) or len(events) > 10_000:
            raise ValueError("Invalid review event list")
        allowed_events = {"opened", "assigned", "approved", "rejected", "request_evidence", "reopened"}
        if any(not isinstance(event, dict)
               or event.get("event_type") not in allowed_events
               or event.get("report_fingerprint") != report_result["fingerprint"]
               for event in events):
            raise ValueError("A review event does not match the signed report")

        result.update({
            "valid": True,
            "reportSignatureValid": True,
            "reviewPacketConsistent": True,
            "reviewCaseStatus": case["status"],
            "reviewEventCount": len(events),
            "trustedReviewHistory": bool(result.get("packetSignatureValid")
                and result.get("packetTrustedIssuer") and result.get("trustedIssuer")
                and result.get("sameIssuerKey")),
        })
        return result
    except (KeyError, TypeError, ValueError, RecursionError, OverflowError):
        return result
