"""Exercise reset token consumption against the Compose PostgreSQL and Redis services."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "postgresql://ledger:ledger-local@127.0.0.1:55432/ledger")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:56379/0")

from iceberg_ledger.api import app
from iceberg_ledger.db import digest, transaction

ORIGIN = {"Origin": "http://localhost:3000"}


def main():
    email = f"reset-{uuid4().hex}@example.test"
    token = uuid4().hex + uuid4().hex
    with TestClient(app) as client:
        response = client.post("/api/auth/signup", headers=ORIGIN, json={
            "email": email, "password": "original-local-password", "workspace": "Reset fixture",
            "legal_acceptance": True,
        })
        assert response.status_code == 201, response.text
        with transaction() as tx:
            user = tx.execute("SELECT id FROM users WHERE email=%s", (email,)).fetchone()["id"]
            tx.execute("INSERT INTO password_resets(digest,user_id,expires_at) VALUES (%s,%s,now()+interval '30 minutes')",
                       (digest(token), user))

        def consume(_):
            with TestClient(app) as other:
                return other.post("/api/auth/password-reset/complete", headers=ORIGIN,
                                  json={"token": token, "password": "replacement-local-password"}).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(pool.map(consume, range(2)))
        assert statuses == [200, 400], statuses
        assert client.get("/api/auth/me").status_code == 401
        assert client.post("/api/auth/login", headers=ORIGIN,
                           json={"email": email, "password": "original-local-password"}).status_code == 401
        assert client.post("/api/auth/login", headers=ORIGIN,
                           json={"email": email, "password": "replacement-local-password"}).status_code == 200
    print("Concurrent password reset consumed once and prior sessions were revoked.")


if __name__ == "__main__":
    main()
