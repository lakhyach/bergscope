"""Read-only MinIO and Celery monitor acceptance against the local Compose fixture."""
import os
from time import monotonic, sleep
from uuid import uuid4

from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

os.environ.setdefault("DATABASE_URL", "postgresql://ledger:ledger-local@127.0.0.1:55432/ledger")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:56379/0")
# This integration client runs on the host, outside the Compose API container.
# Give its read-only preflight the same local MinIO connection used by Compose.
os.environ.setdefault("CUSTOMER_MINIO_ENDPOINT", "http://127.0.0.1:59000")
os.environ.setdefault("CUSTOMER_MINIO_ACCESS_KEY", os.environ.get("MINIO_SCAN_KEY", "ledger-reader"))
os.environ.setdefault("CUSTOMER_MINIO_SECRET_KEY", os.environ.get("MINIO_SCAN_SECRET", "ledger-local-reader"))

from iceberg_ledger.api import app
from iceberg_ledger.db import transaction
from iceberg_ledger.worker import recover

ORIGIN = {"Origin": "http://localhost:3000"}
PREFIX = "warehouse/events/"
S3 = "s3://ledger-demo/" + PREFIX
CONFIG = {"connection": "minio", "scope": {"bucket": "ledger-demo", "prefix": PREFIX},
          "metadata": [S3 + "metadata/00002.metadata.json"], "baseline": [S3 + "metadata/00001.metadata.json"],
          "targets": [S3 + "data/day=2026-10-01/retired-00000.parquet"], "ownership_complete": True,
          "options": {"minimum_age_hours": 0}}


def wait_for(client, base, identity):
    deadline = monotonic() + 30
    while monotonic() < deadline:
        response = client.get(base + "/scans/" + str(identity))
        result = response.json()
        if result["status"] in {"completed", "failed"}:
            assert result["status"] == "completed", result
            return result["report"]["payload"]
        sleep(0.3)
    raise TimeoutError("Timed out waiting for the local Celery worker")


def monitor_run(client, base, known):
    deadline = monotonic() + 25
    while monotonic() < deadline:
        for run in client.get(base + "/scans").json():
            if run["id"] not in known and run["kind"] == "monitor":
                wait_for(client, base, run["id"])
                known.add(run["id"])
                return
        sleep(0.3)
    raise TimeoutError("No monitor run was dispatched")


def main():
    with TestClient(app) as client:
        email = "minio-" + uuid4().hex + "@example.test"
        rejected = client.post("/api/auth/signup", headers=ORIGIN, json={
            "email": email, "password": "local-fixture-test-phrase", "workspace": "MinIO fixture",
        })
        assert rejected.status_code == 422, rejected.text
        signup = client.post("/api/auth/signup", headers=ORIGIN, json={
            "email": email, "password": "local-fixture-test-phrase",
            "workspace": "MinIO fixture", "legal_acceptance": True,
        })
        assert signup.status_code == 201, signup.text
        with transaction() as tx:
            acceptance = tx.execute("SELECT terms_version,privacy_version FROM user_legal_acceptances "
                                     "WHERE user_id=(SELECT id FROM users WHERE email=%s)", (email,)).fetchone()
        assert acceptance == {"terms_version": "2026-12-12", "privacy_version": "2026-12-12"}, acceptance
        workspace = signup.json()["workspace"]
        base = "/api/workspaces/" + workspace
        os.environ["CUSTOMER_MINIO_SCOPE"] = workspace + ":ledger-demo/" + PREFIX
        live = client.post(base + "/scans/live", headers=ORIGIN, json=CONFIG)
        assert live.status_code == 202, live.text
        report = wait_for(client, base, live.json()["id"])
        assert not report["coverageIssues"], report["coverageIssues"]
        assert report["verdict"] == "Retained / Leaked"
        assert any(not finding["latest"] and finding["path"] == CONFIG["targets"][0] for finding in report["findings"])
        feedback = base + "/scans/" + live.json()["id"] + "/feedback"
        assert client.get(feedback).json() == {"feedback": None}
        for rating in (3, 5):
            saved = client.put(feedback, headers=ORIGIN, json={"rating": rating, "message": "Useful for local review"})
            assert saved.status_code == 200, saved.text
            assert client.get(feedback).json()["feedback"]["rating"] == rating
        assert client.put(feedback, json={"message": "Missing origin header"}).status_code == 403
        shared = base + "/feedback"
        assert client.get(shared).json()["items"] == []
        assert client.delete(feedback).status_code == 403
        assert client.delete(feedback, headers=ORIGIN).status_code == 200
        assert client.get(feedback).json() == {"feedback": None}
        saved = client.put(feedback, headers=ORIGIN, json={"message": "Shared for team review", "share_with_admins": True})
        assert saved.status_code == 200, saved.text
        assert client.get(shared).json()["items"][0]["message"] == "Shared for team review"
        assert client.put(feedback, headers=ORIGIN, json={"message": "Private again for review"}).status_code == 200
        assert client.get(shared).json()["items"] == []
        analytics = client.get(base + "/analytics")
        assert analytics.status_code == 200, analytics.text
        sources = analytics.json()["retainedRunsBySource"]
        assert analytics.json()["firstNonSyntheticRunSeconds"] is not None
        assert analytics.json()["firstNonSyntheticCompleteSeconds"] is not None
        assert sources == [{"kind": "live", "completed": 1, "coverage_complete": 1}], sources
        review = base + "/scans/" + live.json()["id"] + "/reviews"
        for action, expected in (("open", "opened"), ("approve", "approved"),
                                 ("reopen", "reopened"), ("reject", "rejected")):
            decision = client.post(review, headers=ORIGIN,
                                   json={"action": action, "note": "Local integration review"})
            assert decision.status_code == 200, decision.text
            assert decision.json()["event"] == expected
        packet = client.get(review + "/export")
        assert packet.status_code == 200, packet.text
        from iceberg_ledger.signing import verify_review_packet
        verified = verify_review_packet(packet.json())
        assert verified["valid"] and verified["reviewHistoryAuthenticated"], verified
        assert verified["reviewCaseStatus"] == "rejected" and verified["reviewEventCount"] == 4
        monitor = client.post(base + "/monitors", headers=ORIGIN,
                              json={"config": CONFIG, "name": "Local fixture monitor", "schedule_hours": 24})
        assert monitor.status_code == 201, monitor.text
        monitor_id = monitor.json()["id"]
        known = {live.json()["id"]}
        try:
            recover.delay()
            monitor_run(client, base, known)
            with transaction(workspace) as tx:
                tx.execute("""UPDATE monitors SET next_run=now(),last_policy=%s
                              WHERE workspace_id=%s AND id=%s""",
                           (Jsonb({"earlier.catalog.table": {"properties": {"history.expire.max-snapshot-age-ms":
                                  "86400000"}}}), workspace, monitor_id))
            recover.delay()
            monitor_run(client, base, known)
            assert any(alert["kind"] == "policy_drift" for alert in client.get(base + "/alerts").json())
            sources = client.get(base + "/analytics").json()["retainedRunsBySource"]
            assert {row["kind"]: row["completed"] for row in sources} == {"live": 1, "monitor": 2}, sources
            print("Live MinIO scan observed noncurrent version; scheduled monitor emitted policy drift.")
        finally:
            client.delete(base + "/monitors/" + monitor_id, headers=ORIGIN)


if __name__ == "__main__":
    main()
