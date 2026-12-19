from io import BytesIO
from time import sleep

import boto3
import pytest
from botocore.exceptions import ClientError
from iceberg_ledger.bundle import read_bundle
from iceberg_ledger.connectors import capture_bundle
from iceberg_ledger.demo import fixture
from iceberg_ledger.engine import RETAINED, analyze
from iceberg_ledger.live import CaptureConfig, iam_policy
from iceberg_ledger.model import AnalysisOptions
from moto import mock_aws


@pytest.mark.parametrize("code", ["SlowDown", "AccessDenied", "NoSuchKey"])
def test_capture_preserves_metadata_provider_errors(monkeypatch, code):
    from iceberg_ledger import connectors

    index, inventory, _ = fixture("versioning")
    monkeypatch.setattr(connectors, "list_inventory", lambda *_: inventory)
    error = ClientError({"Error": {"Code": code}}, "GetObject")

    class S3:
        def get_object(self, **kwargs):
            raise error

    with pytest.raises(ClientError) as caught:
        capture_bundle(S3(), inventory.scope, index.roots, ownership_complete=True)
    assert caught.value is error


@pytest.mark.parametrize("changed_suffix", ["snap-2-list.avro", "snap-2-data.avro", "00002.metadata.json"])
def test_capture_rechecks_all_metadata_objects(monkeypatch, changed_suffix):
    from iceberg_ledger import connectors

    index, inventory, files = fixture("clean")
    monkeypatch.setattr(connectors, "list_inventory", lambda *_: inventory)
    checked = set()

    class S3:
        def get_object(self, *, Bucket, Key):
            uri = f"s3://{Bucket}/{Key}"
            return {"Body": BytesIO(files[uri]), "ETag": "original", "VersionId": "1"}

        def head_object(self, *, Bucket, Key):
            checked.add(Key)
            return {"ETag": "changed" if Key.endswith(changed_suffix) else "original", "VersionId": "1"}

    bundle = read_bundle(capture_bundle(S3(), inventory.scope, index.roots, ownership_complete=True))
    assert any(key.endswith(changed_suffix) for key in checked)
    assert not bundle.index.observations_stable
    report = analyze(bundle, AnalysisOptions())
    assert report["summary"]["wastedBytes"] == 0
    assert any("checkpoint" in issue for issue in report["coverageIssues"])


@mock_aws
def test_readonly_capture_and_markers():
    index, inventory, files = fixture("versioning")
    scope = inventory.scope
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket=scope.bucket)
    s3.put_bucket_versioning(Bucket=scope.bucket, VersioningConfiguration={"Status": "Enabled"})
    for uri, content in files.items():
        s3.put_object(Bucket=scope.bucket, Key=uri.split("/", 3)[3], Body=content)
    path = next(target for target in index.targets if "retired-" in target)
    key = path.split("/", 3)[3]
    s3.put_object(Bucket=scope.bucket, Key=key, Body=b"synthetic")
    # Moto resolves same-second version timestamps ambiguously; let the real delete marker be later.
    sleep(1.05)
    s3.delete_object(Bucket=scope.bucket, Key=key)
    bundle = read_bundle(capture_bundle(s3, scope, index.roots, targets=[path], ownership_complete=True))
    marker = next(version for version in bundle.inventory.versions if version.key == key and version.latest)
    assert marker.marker
    report = analyze(bundle, AnalysisOptions(minimum_age_hours=0))
    assert report["verdict"] == RETAINED
    assert any(finding["path"] == path and not finding["latest"] for finding in report["findings"])


def test_role_policy_is_readonly_and_scoped():
    config = CaptureConfig(scope={"bucket": "audit-bucket", "prefix": "lake"}, catalog="123456789012",
                           namespaces=["warehouse"])
    content = iam_policy(config)
    actions = {action for statement in content["Statement"] for action in statement["Action"]}
    assert actions == {"s3:ListBucket", "s3:ListBucketVersions", "s3:GetBucketVersioning",
                       "s3:GetLifecycleConfiguration", "s3:GetBucketObjectLockConfiguration", "s3:GetObject",
                       "glue:GetTables"}
    assert content["Statement"][0]["Condition"]["StringLike"]["s3:prefix"] == ["lake/", "lake/*"]
    assert all("/metadata/" in resource for resource in content["Statement"][4]["Resource"])
    assert all(resource.startswith("arn:aws:s3:::audit-bucket/lake/") for resource in content["Statement"][4]["Resource"])
    assert content["Statement"][5]["Action"] == ["glue:GetTables"]
    assert all(":database/warehouse" in resource or ":table/warehouse/" in resource
               or resource.endswith(":catalog") for resource in content["Statement"][5]["Resource"])
