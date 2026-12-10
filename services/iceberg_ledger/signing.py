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
                "fingerprint": fingerprint.hex(), "issuedAt": report["issuedAt"]}
    except (KeyError, TypeError, ValueError, InvalidSignature, RecursionError, OverflowError):
        return {"valid": False, "trustedIssuer": False}
