from contextlib import contextmanager
from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

from botocore.exceptions import ClientError, NoCredentialsError
from fastapi.testclient import TestClient
from iceberg_ledger import api as api_module
from iceberg_ledger import live
from iceberg_ledger.billing import PlanScopeExceeded
from iceberg_ledger.live import CaptureConfig


def test_role_trust_policy_binds_verified_principal_and_workspace():
    import pytest

    workspace = uuid4()
    arn = "arn:aws:iam::123456789012:role/platform/capture"
    policy = live.trust_policy(workspace, arn)
    assert policy["Statement"][0]["Principal"] == {"AWS": arn}
    assert policy["Statement"][0]["Condition"]["StringEquals"]["sts:ExternalId"] == str(workspace)
    for invalid in ("*", "arn:aws:sts::123456789012:assumed-role/test/session", arn + "*"):
        with pytest.raises(ValueError):
            live.trust_policy(workspace, invalid)


def test_object_lock_preflight_is_advisory_and_does_not_expose_retention_details(monkeypatch):
    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"},
                           connection="minio", metadata=["s3://customer-lake/warehouse/metadata/v1.json"])

    class S3:
        def get_object_lock_configuration(self, **kwargs):
            return {"ObjectLockConfiguration": {"ObjectLockEnabled": "Enabled", "Rule": {"private": "secret"}}}

        def get_bucket_versioning(self, **kwargs):
            return {"Status": "Enabled"}

        def get_bucket_lifecycle_configuration(self, **kwargs):
            return {}

        def list_object_versions(self, **kwargs):
            return {}

        def get_object(self, **kwargs):
            return {"Body": BytesIO(b"{")}

    monkeypatch.setenv("CUSTOMER_MINIO_ENDPOINT", "https://example.invalid")
    monkeypatch.setenv("CUSTOMER_MINIO_ACCESS_KEY", "test")
    monkeypatch.setenv("CUSTOMER_MINIO_SECRET_KEY", "test")
    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: object())
    monkeypatch.setattr(live, "s3_client", lambda **kwargs: S3())
    result = live.connection_preflight(uuid4(), config)
    check = next(item for item in result["checks"] if item["name"] == "Object Lock context")
    assert result["ok"] and check["status"] == "warning"
    assert "per-version" in check["detail"] and "secret" not in str(result)


def test_lifecycle_rules_are_context_only(monkeypatch):
    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"},
                           connection="minio", metadata=["s3://customer-lake/warehouse/metadata/v1.json"])

    class S3:
        def get_object_lock_configuration(self, **kwargs):
            return {}

        def get_bucket_versioning(self, **kwargs):
            return {"Status": "Enabled"}

        def get_bucket_lifecycle_configuration(self, **kwargs):
            return {"Rules": [{"Status": "Enabled"}, {"Status": "Disabled"}]}

        def list_object_versions(self, **kwargs):
            return {}

        def get_object(self, **kwargs):
            return {"Body": BytesIO(b"{")}

    monkeypatch.setenv("CUSTOMER_MINIO_ENDPOINT", "https://example.invalid")
    monkeypatch.setenv("CUSTOMER_MINIO_ACCESS_KEY", "test")
    monkeypatch.setenv("CUSTOMER_MINIO_SECRET_KEY", "test")
    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: object())
    monkeypatch.setattr(live, "s3_client", lambda **kwargs: S3())
    result = live.connection_preflight(uuid4(), config)
    check = next(item for item in result["checks"] if item["name"] == "Lifecycle context")
    assert result["ok"] and check["status"] == "warning"
    assert "1 enabled" in check["detail"] and "may affect" in check["detail"]


def test_lifecycle_scope_overlap_is_conservative():
    overlap = live.lifecycle_scope_overlap
    assert overlap({"Prefix": "warehouse/"}, "warehouse/db/")
    assert overlap({"Filter": {"Prefix": "warehouse/db/"}}, "warehouse/")
    assert not overlap({"Filter": {"Prefix": "archive/"}}, "warehouse/")
    assert not overlap({"Filter": {"And": {"Prefix": "archive/", "Tags": []}}}, "warehouse/")
    assert overlap({"Filter": {"Tag": {"Key": "env", "Value": "prod"}}}, "warehouse/")
    assert overlap({"Filter": {"ObjectSizeGreaterThan": 100}}, "warehouse/")
    assert overlap({}, "warehouse/")


def test_lifecycle_projection_counts_only_enabled_overlapping_actions():
    projection = live.lifecycle_projection([
        {"Status": "Enabled", "Filter": {"Prefix": "warehouse/"}, "Expiration": {"Days": 30},
         "NoncurrentVersionExpiration": {"NoncurrentDays": 7}, "Transitions": [{"Days": 10}, {"Days": 20}]},
        {"Status": "Enabled", "Filter": {"Prefix": "archive/"}, "Expiration": {"Days": 1}},
        {"Status": "Disabled", "Expiration": {"Days": 1}},
        {"Status": "Enabled", "Filter": {"Tag": {"Key": "env", "Value": "prod"}},
         "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 3}},
    ], "warehouse/events/")
    assert projection["overlappingRules"] == 2
    assert projection["possibleActions"] == {"current_expiration": 1, "noncurrent_expiration": 1,
                                            "transition": 2, "noncurrent_transition": 0, "multipart_cleanup": 1}
    assert "not evaluated" in projection["limitations"]


def test_lifecycle_schedule_is_serializable_and_does_not_expose_filter_tags():
    projection = live.lifecycle_projection([{
        "Status": "Enabled", "Filter": {"Tag": {"Key": "customer", "Value": "private"}},
        "Expiration": {"Date": datetime(2027, 1, 1, tzinfo=UTC), "private": "secret"},
        "NoncurrentVersionExpiration": {"NoncurrentDays": 30, "NewerNoncurrentVersions": 2},
    }], "warehouse/")
    assert projection["scheduleCount"] == 2
    assert projection["schedules"] == [
        {"action": "current_expiration", "schedule": {"Date": "2027-01-01T00:00:00+00:00"},
         "scope": "conditional", "prefix": ""},
        {"action": "noncurrent_expiration", "schedule": {"NoncurrentDays": 30, "NewerNoncurrentVersions": 2},
         "scope": "conditional", "prefix": ""},
    ]


def test_lifecycle_schedule_output_is_bounded():
    projection = live.lifecycle_projection([
        {"Status": "Enabled", "Transitions": [{"Days": 30}] * 105}
    ], "warehouse/")
    assert projection["scheduleCount"] == 105
    assert len(projection["schedules"]) == 100


def test_lifecycle_sample_date_rules_remain_active_for_later_versions():
    from datetime import timedelta

    now = datetime(2026, 12, 18, tzinfo=UTC)
    boundary = now - timedelta(days=2)
    projection = live.lifecycle_projection([
        {"Status": "Enabled", "Expiration": {"Date": boundary}},
        {"Status": "Enabled", "Transitions": [{"Date": now + timedelta(days=1)}]},
    ], "warehouse/")
    sample = live.lifecycle_sample(projection, [
        {"Key": "warehouse/old", "IsLatest": True, "LastModified": boundary - timedelta(seconds=1)},
        {"Key": "warehouse/new", "IsLatest": True, "LastModified": boundary},
    ], now)
    assert sample["pastConfiguredAgeByAction"] == {"current_expiration": 2, "transition": 0}
    assert sample["pastConfiguredAge"] == 2


def test_lifecycle_schedule_distinguishes_prefix_and_conditional_rules():
    projection = live.lifecycle_projection([
        {"Status": "Enabled", "Filter": {"Prefix": "warehouse/events/"}, "Expiration": {"Days": 60}},
        {"Status": "Enabled", "Filter": {"And": {"Prefix": "warehouse/", "Tags": [
            {"Key": "private", "Value": "secret"}], "ObjectSizeGreaterThan": 1024}},
         "Transitions": [{"Days": 30, "StorageClass": "GLACIER"}]},
        {"Status": "Enabled", "Filter": {"Prefix": "elsewhere/"}, "Expiration": {"Days": 1}},
    ], "warehouse/")
    assert projection["schedules"][0]["scope"] == "prefix_only"
    assert projection["schedules"][0]["prefix"] == "warehouse/events/"
    assert projection["schedules"][1]["scope"] == "conditional"
    assert "secret" not in str(projection)
    assert projection["overlappingRules"] == 2


def test_lifecycle_sample_excludes_conditional_and_noncurrent_rules():
    from datetime import timedelta

    now = datetime(2026, 12, 18, tzinfo=UTC)
    projection = live.lifecycle_projection([
        {"Status": "Enabled", "Filter": {"Prefix": "warehouse/a"}, "Expiration": {"Days": 30}},
        {"Status": "Enabled", "Filter": {"Tag": {"Key": "x", "Value": "y"}}, "Transitions": [{"Days": 1}]},
        {"Status": "Enabled", "NoncurrentVersionExpiration": {"NoncurrentDays": 1}},
        {"Status": "Enabled", "Expiration": {"Date": now - timedelta(days=1)}},
    ], "warehouse/")
    versions = [{"Key": "warehouse/a", "IsLatest": True, "LastModified": now - timedelta(days=31)},
                {"Key": "warehouse/b", "IsLatest": True, "LastModified": now - timedelta(days=90)},
                {"Key": "warehouse/a", "IsLatest": False, "LastModified": now - timedelta(days=90)}]
    sample = live.lifecycle_sample(projection, versions, now)
    assert sample["currentVersionsSampled"] == 2
    assert sample["pastConfiguredAge"] == 2
    assert sample["pastConfiguredAgeByAction"] == {"current_expiration": 2, "transition": 0}


def test_lifecycle_sample_counts_overlapping_actions_once_per_version():
    from datetime import timedelta

    now = datetime(2026, 12, 18, tzinfo=UTC)
    projection = live.lifecycle_projection([
        {"Status": "Enabled", "Expiration": {"Days": 30}, "Transitions": [{"Days": 10}]},
    ], "warehouse/")
    versions = [{"Key": "warehouse/a", "IsLatest": True, "LastModified": now - timedelta(days=31)}]
    sample = live.lifecycle_sample(projection, versions, now)
    assert sample["pastConfiguredAge"] == 1
    assert sample["pastConfiguredAgeByAction"] == {"current_expiration": 1, "transition": 1}


def test_lifecycle_report_context_is_signed_payload_safe_and_bounded():
    from types import SimpleNamespace

    now = datetime(2026, 12, 28, tzinfo=UTC)
    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"})
    inventory = SimpleNamespace(
        versions=[
            SimpleNamespace(key="warehouse/a", latest=True, marker=False, modified=now.replace(year=2025)),
            SimpleNamespace(key="warehouse/a", latest=False, marker=True, modified=now.replace(year=2025)),
        ],
        coverage="complete", captured_at=now, versioning="Enabled",
    )
    bundle = SimpleNamespace(
        inventory=inventory,
        index=SimpleNamespace(observations_stable=True),
    )

    class S3:
        def get_bucket_lifecycle_configuration(self, **_kwargs):
            return {"Rules": [{
                "Status": "Enabled",
                "Filter": {"And": {"Prefix": "warehouse/", "Tags": [
                    {"Key": "customer", "Value": "private-customer-value"}]}},
                "Expiration": {"Days": 30, "private": "must-not-escape"},
                "Transitions": [{"Days": 90, "StorageClass": "GLACIER"}],
            }]}

        def get_object_lock_configuration(self, **_kwargs):
            return {"ObjectLockConfiguration": {"ObjectLockEnabled": "Enabled",
                                                "Rule": {"DefaultRetention": {"Days": 999}}}}

    context = live.lifecycle_report_context(S3(), config, bundle, observed_at=now)
    encoded = str(context)
    assert context["schema"] == "bergscope/lifecycle-context-v1"
    assert context["lifecycle"]["status"] == "present"
    assert context["lifecycle"]["overlappingRules"] == 1
    assert context["objectLock"] == "enabled"
    assert context["lifecycle"]["sample"]["sampledObjects"] == 1
    assert context["lifecycle"]["sample"]["pastConfiguredAge"] == 0
    assert "private-customer-value" not in encoded
    assert "must-not-escape" not in encoded
    assert "999" not in encoded
    assert "not object eligibility" in encoded


def test_lifecycle_report_context_marks_unreadable_provider_settings_without_leaking_errors():
    from types import SimpleNamespace

    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"})
    now = datetime(2026, 12, 28, tzinfo=UTC)
    bundle = SimpleNamespace(
        inventory=SimpleNamespace(versions=[], coverage="complete", captured_at=now, versioning="Unversioned"),
        index=SimpleNamespace(observations_stable=True),
    )

    class S3:
        def get_bucket_lifecycle_configuration(self, **_kwargs):
            raise ClientError({"Error": {"Code": "AccessDenied", "Message": "private provider details"}},
                              "GetBucketLifecycleConfiguration")

        def get_object_lock_configuration(self, **_kwargs):
            raise ClientError({"Error": {"Code": "AccessDenied", "Message": "private provider details"}},
                              "GetObjectLockConfiguration")

    context = live.lifecycle_report_context(S3(), config, bundle, observed_at=now)
    assert context["lifecycle"]["status"] == "unavailable"
    assert context["objectLock"] == "unavailable"
    assert context["lifecycle"]["sample"] is None
    assert any("configuration was unavailable" in item for item in context["limitations"])
    assert "private provider details" not in str(context)


def test_lifecycle_report_context_handles_bucket_without_lifecycle_configuration():
    from types import SimpleNamespace

    now = datetime(2026, 12, 28, tzinfo=UTC)
    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"})
    bundle = SimpleNamespace(
        inventory=SimpleNamespace(versions=[], coverage="complete", captured_at=now, versioning="Enabled"),
        index=SimpleNamespace(observations_stable=True),
    )

    class S3:
        def get_bucket_lifecycle_configuration(self, **_kwargs):
            raise ClientError({"Error": {"Code": "NoSuchLifecycleConfiguration"}},
                              "GetBucketLifecycleConfiguration")

        def get_object_lock_configuration(self, **_kwargs):
            raise ClientError({"Error": {"Code": "ObjectLockConfigurationNotFoundError"}},
                              "GetObjectLockConfiguration")

    context = live.lifecycle_report_context(S3(), config, bundle, observed_at=now)
    assert context["lifecycle"]["status"] == "absent"
    assert context["lifecycle"]["sample"]["scheduleListTruncated"] is False
    assert context["lifecycle"]["sample"]["sampledObjects"] == 0


def test_lifecycle_report_context_omits_sample_for_unstable_inventory():
    from types import SimpleNamespace

    now = datetime(2026, 12, 28, tzinfo=UTC)
    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"})
    bundle = SimpleNamespace(
        inventory=SimpleNamespace(versions=[], coverage="complete", captured_at=now, versioning="Enabled"),
        index=SimpleNamespace(observations_stable=False),
    )

    class S3:
        def get_bucket_lifecycle_configuration(self, **_kwargs):
            return {"Rules": []}

        def get_object_lock_configuration(self, **_kwargs):
            raise ClientError({"Error": {"Code": "ObjectLockConfigurationNotFoundError"}},
                              "GetObjectLockConfiguration")

    context = live.lifecycle_report_context(S3(), config, bundle, observed_at=now)
    assert context["lifecycle"]["sample"] is None
    assert any("incomplete or changed" in item for item in context["limitations"])


def test_lifecycle_sample_rounds_age_to_next_utc_midnight():
    from datetime import timedelta, timezone

    projection = live.lifecycle_projection([
        {"Status": "Enabled", "Expiration": {"Days": 3}},
    ], "warehouse/")
    modified = datetime(2026, 12, 15, 10, 30, tzinfo=UTC)
    versions = [{"Key": "warehouse/a", "IsLatest": True,
                 "LastModified": modified.astimezone(timezone(timedelta(hours=5, minutes=30)))}]
    before = datetime(2026, 12, 19, tzinfo=UTC) - timedelta(microseconds=1)
    boundary = datetime(2026, 12, 19, tzinfo=UTC)
    assert live.lifecycle_sample(projection, versions, before)["pastConfiguredAge"] == 0
    assert live.lifecycle_sample(projection, versions, boundary)["pastConfiguredAge"] == 1


def test_noncurrent_sample_uses_successor_including_delete_markers():
    from datetime import timedelta

    now = datetime(2026, 12, 19, tzinfo=UTC)
    projection = live.lifecycle_projection([{
        "Status": "Enabled", "NoncurrentVersionExpiration": {"NoncurrentDays": 3},
        "NoncurrentVersionTransitions": [{"NoncurrentDays": 1, "NewerNoncurrentVersions": 2}],
    }], "warehouse/")
    versions = [{"Key": "warehouse/a", "IsLatest": False, "LastModified": now - timedelta(days=90)}]
    markers = [{"Key": "warehouse/a", "IsLatest": True, "LastModified": now - timedelta(days=4, hours=2)}]
    sample = live.lifecycle_sample(projection, versions, now, markers)
    assert sample["noncurrentVersionsEvaluated"] == 1
    assert sample["noncurrentPastConfiguredAgeByAction"] == {
        "noncurrent_expiration": 1, "noncurrent_transition": 0}
    assert live.lifecycle_sample(projection, versions, now)["noncurrentVersionsEvaluated"] == 0
    markers[0]["LastModified"] = now - timedelta(days=1)
    assert live.lifecycle_sample(projection, versions, now, markers)["noncurrentPastConfiguredAgeByAction"]["noncurrent_expiration"] == 0


def test_preflight_checks_each_glue_namespace_and_reports_truncation(monkeypatch):
    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"},
                           role_arn="arn:aws:iam::123456789012:role/BergscopeReadOnly",
                           catalog="123456789012", namespaces=["first", "second"])
    calls = []

    class Session:
        def client(self, service, **kwargs):
            return self

        def assume_role(self, **kwargs):
            return {"Credentials": {"AccessKeyId": "a", "SecretAccessKey": "s", "SessionToken": "t"}}

        def get_tables(self, **kwargs):
            calls.append(kwargs["DatabaseName"])
            if kwargs["DatabaseName"] == "first":
                return {"TableList": [{"Parameters": {"metadata_location": "s3://customer-lake/warehouse/m.json"}}]}
            return {"TableList": [], "NextToken": "more"}

    class S3:
        def get_object_lock_configuration(self, **kwargs):
            return {}

        def get_bucket_versioning(self, **kwargs):
            return {"Status": "Enabled"}

        def get_bucket_lifecycle_configuration(self, **kwargs):
            return {"Rules": []}

        def list_object_versions(self, **kwargs):
            return {}

        def get_object(self, **kwargs):
            return {"Body": BytesIO(b"{")}

    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: Session())
    monkeypatch.setattr(live, "s3_client", lambda **kwargs: S3())
    result = live.connection_preflight(uuid4(), config)
    checks = {item["name"]: item["status"] for item in result["checks"]}
    assert result["ok"] and checks["Glue discovery coverage"] == checks["Glue scope matches"] == "warning"
    assert calls == ["first"] + ["second"] * 10


def test_preflight_uses_bounded_read_only_checks_and_returns_no_object_data(monkeypatch):
    calls = []
    config = CaptureConfig(
        scope={"bucket": "customer-lake", "prefix": "warehouse"},
        role_arn="arn:aws:iam::123456789012:role/BergscopeReadOnly",
        metadata=["s3://customer-lake/warehouse/db/metadata/v1.metadata.json"],
    )

    class STS:
        def assume_role(self, **kwargs):
            calls.append(("assume_role", kwargs))
            return {"Credentials": {"AccessKeyId": "access", "SecretAccessKey": "secret",
                                     "SessionToken": "session"}}

    class Session:
        def client(self, service, **kwargs):
            assert service == "sts"
            return STS()

    class S3:
        def get_object_lock_configuration(self, **kwargs):
            return {}

        def get_bucket_lifecycle_configuration(self, **kwargs):
            calls.append(("get_bucket_lifecycle_configuration", kwargs))
            return {"Rules": []}

        def get_bucket_versioning(self, **kwargs):
            calls.append(("get_bucket_versioning", kwargs))
            return {"Status": "Enabled"}

        def list_object_versions(self, **kwargs):
            calls.append(("list_object_versions", kwargs))
            return {"Versions": []}

        def get_object(self, **kwargs):
            calls.append(("get_object", kwargs))
            return {"Body": BytesIO(b"{")}

    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: Session())
    monkeypatch.setattr(live, "s3_client", lambda **kwargs: S3())

    result = live.connection_preflight(uuid4(), config)

    assert result["ok"] is True
    assert result["readOnly"] is True
    assert all(item["status"] == "pass" for item in result["checks"])
    assert [call[0] for call in calls] == ["assume_role", "get_bucket_versioning", "get_bucket_lifecycle_configuration",
                                          "list_object_versions", "get_object"]
    assert calls[-1][1]["Range"] == "bytes=0-0"
    inventory_call = next(args for name, args in calls if name == "list_object_versions")
    assert inventory_call == {"Bucket": "customer-lake", "Prefix": "warehouse/", "MaxKeys": 100}
    assert "ContentLength" not in str(result)
    assert "metadata.json" not in str(result)


def test_preflight_reports_unversioned_bucket_as_warning_and_no_metadata_as_inconclusive(monkeypatch):
    config = CaptureConfig(
        scope={"bucket": "customer-lake", "prefix": "warehouse"},
        role_arn="arn:aws:iam::123456789012:role/BergscopeReadOnly",
    )

    class STS:
        def assume_role(self, **kwargs):
            return {"Credentials": {"AccessKeyId": "access", "SecretAccessKey": "secret",
                                     "SessionToken": "session"}}

    class Session:
        def client(self, service, **kwargs):
            return STS()

    class S3:
        def get_object_lock_configuration(self, **kwargs):
            return {}

        def get_bucket_lifecycle_configuration(self, **kwargs):
            return {"Rules": []}

        def get_bucket_versioning(self, **kwargs):
            return {}

        def list_object_versions(self, **kwargs):
            return {"Versions": []}

    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: Session())
    monkeypatch.setattr(live, "s3_client", lambda **kwargs: S3())

    result = live.connection_preflight(uuid4(), config)

    assert result["ok"] is True
    assert next(item for item in result["checks"] if item["name"] == "Bucket versioning")["status"] == "warning"
    assert next(item for item in result["checks"] if item["name"] == "Iceberg metadata")["status"] == "warning"


def test_preflight_sanitizes_assume_role_access_denied(monkeypatch):
    config = CaptureConfig(
        scope={"bucket": "customer-lake", "prefix": "warehouse"},
        role_arn="arn:aws:iam::123456789012:role/BergscopeReadOnly",
    )

    class STS:
        def assume_role(self, **kwargs):
            raise ClientError({"Error": {"Code": "AccessDenied", "Message": "private account detail"}}, "AssumeRole")

    class Session:
        def client(self, service, **kwargs):
            return STS()

    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: Session())

    result = live.connection_preflight(uuid4(), config)

    assert result["ok"] is False
    assert "private account detail" not in str(result)
    assert "trust policy" in result["checks"][0]["detail"]


def test_preflight_selects_glue_metadata_inside_scope_across_pages(monkeypatch):
    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"},
                           role_arn="arn:aws:iam::123456789012:role/ReadOnly",
                           catalog="123456789012", namespaces=["db"])
    reads = []

    class STS:
        def assume_role(self, **kwargs):
            return {"Credentials": {"AccessKeyId": "a", "SecretAccessKey": "b", "SessionToken": "c"}}

    class Glue:
        def get_tables(self, **kwargs):
            if "NextToken" not in kwargs:
                return {"TableList": [{"Parameters": {"metadata_location": "s3://customer-lake/archive/v1.json"}}],
                        "NextToken": "next"}
            return {"TableList": [{"Parameters": {"metadata_location": "s3://customer-lake/warehouse/v2.json"}}]}

    class Session:
        def client(self, service, **kwargs):
            return STS() if service == "sts" else Glue()

    class S3:
        def get_object_lock_configuration(self, **kwargs):
            return {}

        def get_bucket_versioning(self, **kwargs):
            return {"Status": "Enabled"}

        def get_bucket_lifecycle_configuration(self, **kwargs):
            return {"Rules": []}

        def list_object_versions(self, **kwargs):
            return {}

        def get_object(self, **kwargs):
            reads.append(kwargs["Key"])
            return {"Body": BytesIO(b"{")}

    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: Session())
    monkeypatch.setattr(live, "s3_client", lambda **kwargs: S3())
    result = live.connection_preflight(uuid4(), config)
    assert result["ok"]
    assert reads == ["warehouse/v2.json"]


def test_preflight_rejects_metadata_read_denied(monkeypatch):
    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"},
                           connection="minio", metadata=["s3://customer-lake/warehouse/metadata/v1.json"])

    class S3:
        def get_object_lock_configuration(self, **kwargs):
            return {}

        def get_bucket_lifecycle_configuration(self, **kwargs):
            return {"Rules": []}

        def get_bucket_versioning(self, **kwargs):
            return {"Status": "Enabled"}

        def list_object_versions(self, **kwargs):
            return {}

        def get_object(self, **kwargs):
            raise ClientError({"Error": {"Code": "AccessDenied", "Message": "private detail"}}, "GetObject")

    monkeypatch.setenv("CUSTOMER_MINIO_ENDPOINT", "https://example.invalid")
    monkeypatch.setenv("CUSTOMER_MINIO_ACCESS_KEY", "test")
    monkeypatch.setenv("CUSTOMER_MINIO_SECRET_KEY", "test")
    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: object())
    monkeypatch.setattr(live, "s3_client", lambda **kwargs: S3())
    result = live.connection_preflight(uuid4(), config)
    assert result["ok"] is False
    assert "Access denied" in result["checks"][-1]["detail"]
    assert "private detail" not in str(result)


def test_preflight_checks_multiple_selected_metadata_objects(monkeypatch):
    config = CaptureConfig(scope={"bucket": "customer-lake", "prefix": "warehouse"},
                           connection="minio", metadata=[
                               "s3://customer-lake/warehouse/a.json",
                               "s3://customer-lake/warehouse/b.json",
                           ])
    reads = []

    class S3:
        def get_object_lock_configuration(self, **kwargs):
            return {}

        def get_bucket_versioning(self, **kwargs):
            return {"Status": "Enabled"}

        def get_bucket_lifecycle_configuration(self, **kwargs):
            return {"Rules": []}

        def list_object_versions(self, **kwargs):
            return {}

        def get_object(self, **kwargs):
            reads.append(kwargs)
            if kwargs["Key"].endswith("b.json"):
                raise ClientError({"Error": {"Code": "AccessDenied"}}, "GetObject")
            return {"Body": BytesIO(b"{")}

    monkeypatch.setenv("CUSTOMER_MINIO_ENDPOINT", "https://example.invalid")
    monkeypatch.setenv("CUSTOMER_MINIO_ACCESS_KEY", "test")
    monkeypatch.setenv("CUSTOMER_MINIO_SECRET_KEY", "test")
    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: object())
    monkeypatch.setattr(live, "s3_client", lambda **kwargs: S3())
    result = live.connection_preflight(uuid4(), config)
    check = next(item for item in result["checks"] if item["name"] == "Iceberg metadata")
    assert not result["ok"] and check["status"] == "fail"
    assert "1 of 2" in check["detail"] and "Access denied" in check["detail"]
    assert len(reads) == 2 and all(read["Range"] == "bytes=0-0" for read in reads)


def test_preflight_explains_missing_hosted_aws_identity_and_offline_path(monkeypatch):
    config = CaptureConfig(
        scope={"bucket": "customer-lake", "prefix": "warehouse"},
        role_arn="arn:aws:iam::123456789012:role/BergscopeReadOnly",
    )

    class STS:
        def assume_role(self, **kwargs):
            raise NoCredentialsError()

    class Session:
        def client(self, service, **kwargs):
            return STS()

    monkeypatch.setattr(live.boto3, "Session", lambda **kwargs: Session())

    result = live.connection_preflight(uuid4(), config)

    assert result["ok"] is False
    detail = result["checks"][0]["detail"]
    assert "hosted AWS identity is unavailable" in detail
    assert "Inspector CLI" in detail
    assert "credentials" not in detail.lower()


def test_preflight_endpoint_requires_admin_and_keeps_scope_unbound(monkeypatch):
    workspace = uuid4()
    seen = {}

    class Result:
        def fetchone(self):
            return None

    class Transaction:
        def execute(self, query, params):
            seen["scope_query"] = (query, params)
            return Result()

    @contextmanager
    def transaction(scope):
        seen["transaction_scope"] = scope
        yield Transaction()

    def workspace_access(request, target, role, allow_key):
        seen["access"] = (target, role, allow_key)
        return "admin"

    def enforce(*_args, **_kwargs):
        raise AssertionError("preflight must not bind an unconfirmed plan scope")

    monkeypatch.setattr(api_module, "check_origin", lambda _request: None)
    monkeypatch.setattr(api_module, "workspace_access", workspace_access)
    monkeypatch.setattr(api_module, "check_live_config", lambda _workspace, _config: None)
    monkeypatch.setattr(api_module, "rate", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "enforce_design_partner_scope", enforce)
    monkeypatch.setattr(api_module, "connection_preflight", lambda *_args: {
        "ok": True, "readOnly": True, "checks": [],
    })

    with TestClient(api_module.app) as client:
        response = client.post(f"/api/workspaces/{workspace}/preflight", json={
            "scope": {"bucket": "customer-lake", "prefix": "warehouse"},
            "role_arn": "arn:aws:iam::123456789012:role/BergscopeReadOnly",
            "metadata": ["s3://customer-lake/warehouse/db/metadata/v1.metadata.json"],
        })

    assert response.status_code == 200
    assert response.json()["readOnly"] is True
    assert seen["access"] == (workspace, "admin", False)
    assert seen["transaction_scope"] == workspace
    assert "workspace_plan_scopes" in seen["scope_query"][0]


def test_preflight_endpoint_rejects_a_prefix_outside_the_bound_plan_scope(monkeypatch):
    workspace = uuid4()

    class Result:
        def fetchone(self):
            return {"bucket": "customer-lake", "prefix": "approved/"}

    class Transaction:
        def execute(self, _query, _params):
            return Result()

    @contextmanager
    def transaction(_scope):
        yield Transaction()

    monkeypatch.setattr(api_module, "check_origin", lambda _request: None)
    monkeypatch.setattr(api_module, "workspace_access", lambda *_args, **_kwargs: "admin")
    monkeypatch.setattr(api_module, "check_live_config", lambda _workspace, _config: None)
    monkeypatch.setattr(api_module, "rate", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(api_module, "transaction", transaction)
    monkeypatch.setattr(api_module, "enforce_design_partner_scope",
                        lambda *_args, **_kwargs: (_ for _ in ()).throw(PlanScopeExceeded("outside plan scope")))
    monkeypatch.setattr(api_module, "connection_preflight",
                        lambda *_args: (_ for _ in ()).throw(AssertionError("must reject before AWS checks")))

    with TestClient(api_module.app) as client:
        response = client.post(f"/api/workspaces/{workspace}/preflight", json={
            "scope": {"bucket": "customer-lake", "prefix": "other"},
            "role_arn": "arn:aws:iam::123456789012:role/BergscopeReadOnly",
        })

    assert response.status_code == 402
    assert response.json()["detail"] == "outside plan scope"
