from contextlib import contextmanager
from uuid import uuid4

import pytest
from iceberg_ledger import worker


@pytest.mark.parametrize("category", ["CloudAccessDenied", "CloudResourceMissing", "CloudCredentialsExpired",
                                      "CloudServiceUnavailable"])
def test_cloud_failure_returns_actionable_sanitized_message(monkeypatch, category):
    writes = []

    class Result:
        def fetchone(self):
            return None

    class Transaction:
        def execute(self, query, params):
            writes.append((query, params))
            return Result()

    @contextmanager
    def transaction(scope):
        yield Transaction()

    monkeypatch.setattr(worker, "transaction", transaction)
    worker.fail_run(uuid4(), uuid4(), uuid4(), category)
    assert writes[0][1][0] == worker.CLOUD_FAILURE_MESSAGES[category]
    assert "check" in writes[0][1][0].lower()
