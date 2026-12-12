import os
from typing import Literal

import boto3
from pydantic import Field

from .bundle import MAX_TABLES, Root, Selection
from .connectors import CLIENT_CONFIG, capture_bundle, glue_roots, s3_client
from .model import AnalysisOptions, Model, Scope


class CaptureConfig(Model):
    scope: Scope
    region: str = Field(default="us-east-1", pattern=r"^[a-z][a-z-]{2,30}[0-9]$")
    role_arn: str | None = Field(default=None, pattern=r"^arn:aws:iam::[0-9]{12}:role/[A-Za-z0-9_+=,.@/-]{1,512}$")
    catalog: str | None = Field(default=None, pattern=r"^[0-9]{12}$")
    namespaces: list[str] = Field(default_factory=list, max_length=20)
    metadata: list[str] = Field(default_factory=list, max_length=MAX_TABLES)
    baseline: list[str] = Field(default_factory=list, max_length=100)
    targets: list[str] = Field(default_factory=list, max_length=50_000)
    selection: Selection | None = None
    ownership_complete: bool = False
    confirm_no_active_tables: bool = False
    connection: Literal["aws", "minio"] = "aws"
    options: AnalysisOptions = Field(default_factory=AnalysisOptions)


def captured(workspace, config: CaptureConfig):
    if config.connection == "minio":
        endpoint = os.environ.get("CUSTOMER_MINIO_ENDPOINT")
        if not endpoint or config.catalog:
            raise ValueError("MinIO is available only through the operator-configured endpoint")
        region = config.region
        session = boto3.Session(
            aws_access_key_id=os.environ["CUSTOMER_MINIO_ACCESS_KEY"],
            aws_secret_access_key=os.environ["CUSTOMER_MINIO_SECRET_KEY"], region_name=region,
        )
    else:
        endpoint = None
        region = config.region
        if not config.role_arn:
            raise ValueError("AWS scans require a customer-owned cross-account read-only role")
        session = boto3.Session(region_name=region)
        role = session.client("sts", config=CLIENT_CONFIG).assume_role(
            RoleArn=config.role_arn, RoleSessionName="iceberg-ledger-readonly", ExternalId=str(workspace),
            DurationSeconds=900,
        )["Credentials"]
        session = boto3.Session(
            aws_access_key_id=role["AccessKeyId"], aws_secret_access_key=role["SecretAccessKey"],
            aws_session_token=role["SessionToken"], region_name=region,
        )

    s3 = s3_client(region=region, endpoint=endpoint, session=session)
    check = None
    if config.catalog:
        if not config.namespaces:
            raise ValueError("Select at least one Glue namespace")
        glue = session.client("glue", config=CLIENT_CONFIG)

        def check():
            return glue_roots(glue, config.catalog, config.namespaces, config.scope)
        roots = check()
    else:
        roots = [Root.from_location(uri, "manual", index) for index, uri in enumerate(config.metadata)]
    roots += [Root.from_location(uri, "baseline", index, baseline=True)
              for index, uri in enumerate(config.baseline)]
    return capture_bundle(s3, config.scope, roots, targets=config.targets, ownership_complete=config.ownership_complete,
                          root_check=check, selection=config.selection,
                          confirmed_empty=config.confirm_no_active_tables,
                          source="Live MinIO" if endpoint else "Live AWS")


def iam_policy(config: CaptureConfig):
    bucket = config.scope.bucket
    prefix = config.scope.prefix
    statements = [
        {"Effect": "Allow", "Action": ["s3:ListBucket", "s3:ListBucketVersions"], "Resource": f"arn:aws:s3:::{bucket}",
         "Condition": {"StringLike": {"s3:prefix": [prefix, f"{prefix}*"]}}},
        {"Effect": "Allow", "Action": ["s3:GetBucketVersioning"], "Resource": f"arn:aws:s3:::{bucket}"},
        {"Effect": "Allow", "Action": ["s3:GetObject", "s3:GetObjectVersion"],
         "Resource": [f"arn:aws:s3:::{bucket}/{prefix}{directory}/*{suffix}"
                      for directory in ("metadata", "*/metadata") for suffix in (".json", ".json.gz", ".avro")]},
    ]
    if config.catalog:
        if not config.namespaces or any(not n.replace("_", "").replace("-", "").isalnum() for n in config.namespaces):
            raise ValueError("Glue namespaces must be literal names")
        arn = f"arn:aws:glue:{config.region}:{config.catalog}"
        statements.append({"Effect": "Allow", "Action": ["glue:GetTable", "glue:GetTables"], "Resource": [
            f"{arn}:catalog", *(f"{arn}:database/{name}" for name in config.namespaces),
            *(f"{arn}:table/{name}/*" for name in config.namespaces),
        ]})
    return {"Version": "2012-10-17", "Statement": statements}
