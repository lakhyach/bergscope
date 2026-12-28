from fastapi.responses import JSONResponse
from iceberg_ledger import api as api_module


def test_liveness_does_not_touch_database_or_redis(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused.invalid/test")
    monkeypatch.setattr(api_module, "transaction", lambda: (_ for _ in ()).throw(
        AssertionError("liveness must not connect to PostgreSQL")))
    monkeypatch.setattr(api_module, "redis_client", lambda: (_ for _ in ()).throw(
        AssertionError("liveness must not connect to Redis")))

    assert api_module.live() == {"status": "alive"}


class RedisHealth:
    def __init__(self, heartbeat):
        self.heartbeat = heartbeat

    def ping(self):
        return True

    def get(self, key):
        assert key == api_module.WORKER_HEARTBEAT_KEY
        return self.heartbeat


def test_health_reports_stale_worker_as_degraded(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(api_module, "redis_client", lambda: RedisHealth(None))

    response = api_module.health()

    assert isinstance(response, JSONResponse)
    assert response.status_code == 503
    assert b'"worker":"stale"' in response.body


def test_health_requires_api_dependencies_and_worker_heartbeat(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(api_module, "redis_client", lambda: RedisHealth("ok"))

    assert api_module.health() == {
        "status": "ready", "database": False, "database_state": "not_configured",
        "redis": "ready", "worker": "ready",
    }


def test_health_reports_partial_scheduler_recovery_without_marking_service_unready(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(api_module, "redis_client", lambda: RedisHealth("degraded:2"))

    response = api_module.health()

    assert isinstance(response, JSONResponse)
    assert response.status_code == 200
    assert b'"status":"degraded"' in response.body
    assert b'"worker":"partial"' in response.body
    assert b'"recovery_failures":2' in response.body
