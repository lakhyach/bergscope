import base64
import re
import subprocess
import tempfile
from pathlib import Path


def verify_timestamp(fingerprint, encoded_response, trusted_ca):
    if not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
        raise ValueError("Invalid SHA-256 fingerprint")
    response = base64.b64decode(encoded_response, validate=True)
    if len(response) > 64 * 1024:
        raise ValueError("Timestamp response exceeds the request limit")
    with tempfile.TemporaryDirectory(prefix="ledger-time-") as directory:
        token = Path(directory) / "timestamp.tsr"
        certificate = Path(directory) / "trusted.pem"
        token.write_bytes(response)
        certificate.write_text(trusted_ca, encoding="ascii")
        check = subprocess.run(
            ["openssl", "ts", "-verify", "-digest", fingerprint, "-in", str(token), "-CAfile", str(certificate)],
            capture_output=True, timeout=5, check=False,
        )
        if check.returncode:
            return {"valid": False, "fingerprint": fingerprint}
        metadata = subprocess.run(
            ["openssl", "ts", "-reply", "-in", str(token), "-text"],
            capture_output=True, timeout=5, check=True,
        ).stdout.decode("utf-8", errors="replace")
    stamp = re.search(r"^Time stamp:\s*(.+)$", metadata, re.MULTILINE)
    return {"valid": True, "fingerprint": fingerprint, "timestamp": stamp.group(1) if stamp else None,
            "source": "RFC 3161 timestamp authority"}
