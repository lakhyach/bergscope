import pytest
from iceberg_ledger.compare import compare_reports
from iceberg_ledger.signing import key_from_env, sign


def test_compare_validates_signatures_and_scope():
    key = key_from_env()
    payload = {"engine": "0.1.2", "scope": {"bucket": "lake", "prefix": "prod/"}, "coverageIssues": [],
               "policy": {"catalog.ns.table": {"tableUuid": "one"}},
               "summary": {"wastedBytes": 10, "monthlyUsd": "1.00"}}
    before = sign(payload, key)
    after = sign({**payload, "summary": {"wastedBytes": 15, "monthlyUsd": "2.00"}}, key)
    trusted = [key.public_key().public_bytes_raw()]
    assert compare_reports(before, after, trusted)["delta"] == {"wastedBytes": 5, "monthlyUsd": "1.00000000"}
    with pytest.raises(ValueError, match="different scope"):
        compare_reports(before, sign({**payload, "engine": "other"}, key), trusted)
    with pytest.raises(ValueError, match="signatures"):
        compare_reports(before, {**after, "fingerprint": "0" * 64}, trusted)
    with pytest.raises(ValueError, match="incomplete coverage"):
        compare_reports(before, sign({**payload, "coverageIssues": ["denied"]}, key), trusted)
    with pytest.raises(ValueError, match="table identities"):
        compare_reports(before, sign({**payload, "policy": {"catalog.ns.table": {"tableUuid": "two"}}}, key), trusted)


def test_compare_omits_partial_cost_delta():
    key = key_from_env()
    payload = {"engine": "0.1.2", "coverageIssues": [], "policy": {"table": {"tableUuid": "one"}},
               "summary": {"wastedBytes": 10, "monthlyUsd": "1", "unpricedBytes": 5}}
    report = sign(payload, key)
    assert "monthlyUsd" not in compare_reports(report, report, [key.public_key().public_bytes_raw()])["delta"]
