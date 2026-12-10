"""Exercise RFC 3161 with a generated, local timestamping authority."""
import base64
import os
import subprocess
import tempfile
from pathlib import Path

from iceberg_ledger.timestamp import verify_timestamp


def run(*arguments, directory):
    return subprocess.run(["openssl", *arguments], cwd=directory,
                          check=True, capture_output=True)


def main():
    fingerprint = "76" * 32
    with tempfile.TemporaryDirectory() as directory:
        prev = os.environ.get("OPENSSL_CONF")
        with Path(directory, "config.cnf").open("w", encoding="ascii") as config:
            config.write("""[ tsa ]
default_tsa = tsa_config
[ tsa_config ]
serial = serial
crypto_device = builtin
signer_cert = tsa.pem
signer_key = tsa.key
signer_digest = sha256
default_policy = 1.3.6.1.4.1.55555.1
digests = sha256
accuracy = secs:1
ordering = yes
tsa_name = yes
ess_cert_id_chain = no
""")
        Path(directory, "serial").write_text("01\n", encoding="ascii")
        run("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=Ledger Test TSA",
            "-keyout", "tsa.key", "-out", "tsa.pem", "-days", "1",
            "-addext", "extendedKeyUsage=critical,timeStamping", directory=directory)
        run("ts", "-query", "-digest", fingerprint, "-sha256", "-cert", "-out", "proof.tsq", directory=directory)
        run("ts", "-reply", "-config", "config.cnf", "-queryfile", "proof.tsq", "-out", "proof.tsr",
            directory=directory)
        response = base64.b64encode(Path(directory, "proof.tsr").read_bytes()).decode()
        ca = Path(directory, "tsa.pem").read_text(encoding="ascii")
        checked = verify_timestamp(fingerprint, response, ca)
        assert checked["valid"] and checked["timestamp"], checked
        assert not verify_timestamp("91" * 32, response, ca)["valid"]
        assert os.environ.get("OPENSSL_CONF") == prev
        print("RFC 3161 token validated with local test authority; different imprint rejected.")


if __name__ == "__main__":
    main()
