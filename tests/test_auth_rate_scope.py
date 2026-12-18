from fastapi import Request
from iceberg_ledger import api


def test_auth_rate_is_scoped_to_request_client(monkeypatch):
    calls = []
    monkeypatch.setattr(api, "rate", lambda *args, **kwargs: calls.append((args, kwargs)))
    request = Request({"type": "http", "headers": [], "client": ("192.0.2.1", 1234)})
    api.auth_rate(request)
    assert calls == [(("account:auth-ip", 120), {"request": request})]
