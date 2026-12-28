import os
import re
from datetime import UTC, date, datetime, timedelta
from typing import Literal

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, PartialCredentialsError
from pydantic import Field

from .bundle import MAX_TABLES, Root, Selection, read_bundle
from .connectors import CLIENT_CONFIG, capture_bundle, glue_roots, s3_client
from .model import AnalysisOptions, Model, Scope, location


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


def captured(workspace, config: CaptureConfig, include_lifecycle_context=False):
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
    data = capture_bundle(s3, config.scope, roots, targets=config.targets, ownership_complete=config.ownership_complete,
                          root_check=check, selection=config.selection,
                          confirmed_empty=config.confirm_no_active_tables,
                          source="Live MinIO" if endpoint else "Live AWS")
    if not include_lifecycle_context:
        return data
    bundle = read_bundle(data)
    provider = "Operator-configured S3-compatible storage" if endpoint else "Amazon S3"
    return data, lifecycle_report_context(s3, config, bundle, provider)


def lifecycle_report_context(s3, config, bundle, provider="Amazon S3", observed_at=None):
    """Return a bounded, sanitized provider snapshot for inclusion in a signed live report."""
    observed_at = observed_at or datetime.now(UTC)
    lifecycle_status = "unavailable"
    rules = []
    try:
        response = s3.get_bucket_lifecycle_configuration(Bucket=config.scope.bucket)
        rules = response.get("Rules", [])
        lifecycle_status = "present" if rules else "present_empty"
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "")
        if code == "NoSuchLifecycleConfiguration":
            lifecycle_status = "absent"
        # Deliberately omit provider messages and rule contents from failures.
    except (BotoCoreError, OSError):
        pass

    projection = lifecycle_projection(rules, config.scope.prefix) if lifecycle_status in {"present", "present_empty"} else {
        "overlappingRules": None,
        "possibleActions": {"current_expiration": None, "noncurrent_expiration": None,
                            "transition": None, "noncurrent_transition": None, "multipart_cleanup": None},
        "schedules": [], "scheduleCount": None,
        "limitations": "Lifecycle configuration could not be read; verify provider rules and processing state separately.",
    }

    object_lock_status = "unavailable"
    try:
        lock = s3.get_object_lock_configuration(Bucket=config.scope.bucket).get("ObjectLockConfiguration", {})
        object_lock_status = "enabled" if lock.get("ObjectLockEnabled") == "Enabled" else "not_enabled"
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "ObjectLockConfigurationNotFoundError":
            object_lock_status = "not_enabled"
    except (BotoCoreError, OSError):
        pass

    # Preserve complete object-version groups in a deterministic bounded sample. The report never
    # includes these object keys; only the sample counts are retained.
    grouped = {}
    for item in bundle.inventory.versions:
        grouped.setdefault(item.key, []).append(item)
    sampled = []
    sampled_keys = 0
    truncated = False
    for key in sorted(grouped):
        group = grouped[key]
        if len(sampled) + len(group) > 5000:
            truncated = True
            continue
        sampled_keys += 1
        sampled.extend(group)
    if len(bundle.inventory.versions) > len(sampled):
        truncated = True
    sample = None
    if (bundle.inventory.coverage == "complete" and bundle.index.observations_stable
            and lifecycle_status != "unavailable"):
        versions = [{"Key": item.key, "IsLatest": item.latest, "LastModified": item.modified}
                    for item in sampled if not item.marker]
        markers = [{"Key": item.key, "IsLatest": item.latest, "LastModified": item.modified}
                   for item in sampled if item.marker]
        sample = lifecycle_sample(projection, versions, observed_at, markers)
        sample.update({"sampledObjects": sampled_keys, "sampledVersions": len(sampled),
                       "sampleLimitVersions": 5000, "sampleTruncated": truncated})

    schedules = [{"action": entry["action"], "scope": entry["scope"], "schedule": entry["schedule"]}
                 for entry in projection["schedules"]]
    limitations = [projection["limitations"],
                   "A schedule-age overlap is not object eligibility, a deletion, or completed provider processing.",
                   "The lifecycle snapshot is observed after the inventory capture and is not an atomic provider snapshot.",
                   "Object Lock status is bucket-level only; individual retention dates and legal holds were not evaluated."]
    if bundle.inventory.coverage != "complete" or not bundle.index.observations_stable:
        limitations.append("The inventory was incomplete or changed during capture; no age-overlap sample is reported.")
    elif lifecycle_status == "unavailable":
        limitations.append("No age-overlap sample is reported because the provider lifecycle configuration was unavailable.")
    elif truncated:
        limitations.append("The deterministic object-key sample is capped at 5,000 versions and may not represent the full prefix.")
    return {
        "schema": "bergscope/lifecycle-context-v1",
        "provider": provider,
        "observedAt": observed_at.isoformat(),
        "inventoryCapturedAt": bundle.inventory.captured_at.isoformat(),
        "inventoryCoverage": bundle.inventory.coverage,
        "observationsStable": bundle.index.observations_stable,
        "versioning": bundle.inventory.versioning,
        "objectLock": object_lock_status,
        "lifecycle": {
            "status": lifecycle_status,
            "enabledRules": sum(rule.get("Status") == "Enabled" for rule in rules)
            if lifecycle_status in {"present", "present_empty"} else None,
            "overlappingRules": projection["overlappingRules"],
            "possibleActions": projection["possibleActions"],
            "schedules": schedules,
            "scheduleCount": projection["scheduleCount"],
            "sample": sample,
        },
        "limitations": limitations,
    }


def trust_policy(workspace, principal):
    """Generate a role trust document for a verified Bergscope AWS principal."""
    if not re.fullmatch(r"arn:aws:iam::[0-9]{12}:(?:root|role/[A-Za-z0-9_+=,.@/-]{1,512})", principal):
        raise ValueError("Enter a verified AWS account root or IAM role ARN, not an STS session ARN.")
    return {"Version": "2012-10-17", "Statement": [{
        "Effect": "Allow", "Principal": {"AWS": principal}, "Action": "sts:AssumeRole",
        "Condition": {"StringEquals": {"sts:ExternalId": str(workspace)}},
    }]}


def iam_policy(config: CaptureConfig):
    bucket = config.scope.bucket
    prefix = config.scope.prefix
    statements = [
        {"Effect": "Allow", "Action": ["s3:ListBucket", "s3:ListBucketVersions"], "Resource": f"arn:aws:s3:::{bucket}",
         "Condition": {"StringLike": {"s3:prefix": [prefix, f"{prefix}*"]}}},
        {"Effect": "Allow", "Action": ["s3:GetBucketVersioning"], "Resource": f"arn:aws:s3:::{bucket}"},
        {"Effect": "Allow", "Action": ["s3:GetLifecycleConfiguration"], "Resource": f"arn:aws:s3:::{bucket}"},
        {"Effect": "Allow", "Action": ["s3:GetBucketObjectLockConfiguration"], "Resource": f"arn:aws:s3:::{bucket}"},
        {"Effect": "Allow", "Action": ["s3:GetObject"],
         "Resource": [f"arn:aws:s3:::{bucket}/{prefix}{directory}/*{suffix}"
                      for directory in ("metadata", "*/metadata") for suffix in (".json", ".json.gz", ".avro")]},
    ]
    if config.catalog:
        if not config.namespaces or any(not n.replace("_", "").replace("-", "").isalnum() for n in config.namespaces):
            raise ValueError("Glue namespaces must be literal names")
        arn = f"arn:aws:glue:{config.region}:{config.catalog}"
        statements.append({"Effect": "Allow", "Action": ["glue:GetTables"], "Resource": [
            f"{arn}:catalog", *(f"{arn}:database/{name}" for name in config.namespaces),
            *(f"{arn}:table/{name}/*" for name in config.namespaces),
        ]})
    return {"Version": "2012-10-17", "Statement": statements}


def lifecycle_scope_overlap(rule, scope_prefix):
    """Return whether a rule could apply to any key in the scoped prefix.

    Tags and object sizes are unknown during preflight, so they cannot exclude a rule.
    """
    filters = rule.get("Filter")
    if filters is None:
        prefix = rule.get("Prefix", "")
    else:
        prefix = filters.get("And", filters).get("Prefix", "")
    if not isinstance(prefix, str):
        return True
    return scope_prefix.startswith(prefix) or prefix.startswith(scope_prefix)


def lifecycle_projection(rules, scope_prefix):
    """Summarize possible actions for overlapping rules, without asserting object eligibility."""
    actions = {"current_expiration": 0, "noncurrent_expiration": 0, "transition": 0,
               "noncurrent_transition": 0, "multipart_cleanup": 0}
    fields = {"Expiration": "current_expiration", "NoncurrentVersionExpiration": "noncurrent_expiration",
              "Transitions": "transition", "NoncurrentVersionTransitions": "noncurrent_transition",
              "AbortIncompleteMultipartUpload": "multipart_cleanup"}
    overlapping = 0
    schedules = []
    for rule in rules:
        if rule.get("Status") != "Enabled" or not lifecycle_scope_overlap(rule, scope_prefix):
            continue
        overlapping += 1
        filters = rule.get("Filter") or {}
        combined = filters.get("And") or filters
        rule_prefix = combined.get("Prefix", rule.get("Prefix", ""))
        conditional = any(key in combined for key in ("Tag", "Tags", "ObjectSizeGreaterThan", "ObjectSizeLessThan"))
        for field, action in fields.items():
            value = rule.get(field)
            if value:
                actions[action] += len(value) if isinstance(value, list) else 1
                for entry in value if isinstance(value, list) else [value]:
                    if not isinstance(entry, dict):
                        continue
                    # Return only schedule fields, never tag values or arbitrary provider data.
                    schedule = {key: entry[key].isoformat() if isinstance(entry[key], date) else entry[key] for key in (
                        "Days", "Date", "NoncurrentDays", "NewerNoncurrentVersions",
                        "StorageClass", "DaysAfterInitiation", "ExpiredObjectDeleteMarker"
                    ) if key in entry}
                    schedules.append({"action": action, "schedule": schedule,
                                      "scope": "conditional" if conditional else "prefix_only",
                                      "prefix": rule_prefix if isinstance(rule_prefix, str) else None})
    return {"overlappingRules": overlapping, "possibleActions": actions,
            "schedules": schedules[:100], "scheduleCount": len(schedules),
            "limitations": "Prefix overlap only. Tags, sizes, object ages and provider processing state are not evaluated."}


def lifecycle_sample(projection, versions, now, delete_markers=()):
    """Estimate age overlap for a bounded listing. Never assert lifecycle eligibility."""
    schedules = projection.get("schedules", []) if projection else []
    schedule_count = projection.get("scheduleCount") if projection else None
    current = [v for v in versions if v.get("IsLatest") is True and v.get("LastModified")]
    matches = set()
    by_action = {"current_expiration": set(), "transition": set()}
    for index, version in enumerate(current):
        modified = version["LastModified"]
        if not isinstance(modified, datetime) or modified.utcoffset() is None:
            continue
        for rule in schedules:
            if rule.get("scope") != "prefix_only" or rule.get("prefix") is None:
                continue
            if not version.get("Key", "").startswith(rule["prefix"]):
                continue
            if rule["action"] not in {"current_expiration", "transition"}:
                continue
            days = rule["schedule"].get("Days")
            scheduled_date = rule["schedule"].get("Date")
            date_reached = False
            if isinstance(scheduled_date, str):
                try:
                    boundary = datetime.fromisoformat(scheduled_date)
                    # Date-based S3 rules remain in effect for later objects as well.
                    date_reached = boundary.utcoffset() is not None and now >= boundary
                except ValueError:
                    pass
            age_reached = False
            if type(days) is int and 0 < days <= 36500:
                # S3 rounds creation time plus the configured days up to the next UTC midnight.
                try:
                    threshold = (modified.astimezone(UTC) + timedelta(days=days)).replace(
                        hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                    age_reached = now >= threshold
                except OverflowError:
                    pass
            if date_reached or age_reached:
                matches.add(index)
                by_action[rule["action"]].add(index)
    # A noncurrent age starts when its successor was created, including a delete marker.
    # Ambiguous timestamps and versions requiring a retained-version count are excluded.
    by_key = {}
    for version in [*versions, *delete_markers]:
        modified = version.get("LastModified")
        if isinstance(modified, datetime) and modified.utcoffset() is not None:
            by_key.setdefault(version.get("Key"), []).append(version)
    noncurrent = {"noncurrent_expiration": 0, "noncurrent_transition": 0}
    evaluated = 0
    for key, group in by_key.items():
        if not isinstance(key, str):
            continue
        ordered = sorted(group, key=lambda v: v["LastModified"], reverse=True)
        for index, version in enumerate(ordered):
            if version.get("IsLatest") is not False or index == 0:
                continue
            successor = ordered[index - 1]["LastModified"]
            modified = version["LastModified"]
            if successor <= modified or (index > 1 and ordered[index - 2]["LastModified"] == successor):
                continue
            evaluated += 1
            matched = set()
            for rule in schedules:
                if (rule.get("scope") != "prefix_only" or rule.get("prefix") is None
                        or not key.startswith(rule["prefix"]) or rule["action"] not in noncurrent):
                    continue
                schedule = rule["schedule"]
                if "NewerNoncurrentVersions" in schedule:
                    continue
                days = schedule.get("NoncurrentDays")
                if type(days) is not int or not 0 < days <= 36500:
                    continue
                try:
                    threshold = (successor.astimezone(UTC) + timedelta(days=days)).replace(
                        hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                except OverflowError:
                    continue
                if now >= threshold:
                    matched.add(rule["action"])
            for action in matched:
                noncurrent[action] += 1
    return {"currentVersionsSampled": len(current), "pastConfiguredAge": len(matches),
            "noncurrentVersionsEvaluated": evaluated, "noncurrentPastConfiguredAgeByAction": noncurrent,
            "pastConfiguredAgeByAction": {action: len(indices) for action, indices in by_action.items()},
            "scheduleListTruncated": bool(type(schedule_count) is int and schedule_count > len(schedules)),
            "limitations": "Bounded listing only. Age rules use the next UTC midnight as in AWS S3. "
                           "Other S3-compatible providers may differ. Noncurrent age uses an observed successor; "
                           "rules with retained-version counts and ambiguous timestamps are excluded. "
                           "Tag/size rules and provider processing are not evaluated. Date rules remain active after their "
                           "configured date. It does not establish eligibility or deletion."}


def connection_preflight(workspace, config: CaptureConfig):
    """Run bounded read-only access checks without inventorying or storing customer data."""
    checks = []
    projection = None

    def add(name, status, detail):
        checks.append({"name": name, "status": status, "detail": detail})

    def detail_for(error, action):
        code = error.response.get("Error", {}).get("Code", "") if isinstance(error, ClientError) else ""
        if isinstance(error, (NoCredentialsError, PartialCredentialsError)):
            return ("Bergscope's hosted AWS identity is unavailable, so it cannot call STS to assume your role. "
                    "Ask Bergscope support to confirm hosted AWS access, or use the Inspector CLI to create an "
                    "offline bundle.")
        if code in {"AccessDenied", "AccessDeniedException", "403", "UnauthorizedAccess"}:
            return f"Access denied for {action}. Check the role trust policy and the generated read-only policy."
        if code in {"NoSuchBucket", "NotFound", "404"}:
            return "The bucket or object was not found. Check the configured bucket and prefix."
        if code:
            return f"AWS returned {code} for {action}. Check the account, region, and scoped policy."
        if isinstance(error, BotoCoreError):
            return f"Could not reach the configured service for {action}. Check the region and network access."
        return f"The read-only check for {action} failed. Review the configuration and try again."

    try:
        if config.connection == "minio":
            endpoint = os.environ.get("CUSTOMER_MINIO_ENDPOINT")
            if not endpoint or config.catalog:
                raise ValueError("MinIO preflight requires the operator-configured endpoint and no Glue catalog")
            session = boto3.Session(
                aws_access_key_id=os.environ["CUSTOMER_MINIO_ACCESS_KEY"],
                aws_secret_access_key=os.environ["CUSTOMER_MINIO_SECRET_KEY"], region_name=config.region,
            )
            source = "operator-configured object store"
        else:
            if not config.role_arn:
                raise ValueError("AWS preflight requires a customer-owned read-only role ARN")
            role = boto3.Session(region_name=config.region).client("sts", config=CLIENT_CONFIG).assume_role(
                RoleArn=config.role_arn, RoleSessionName="iceberg-ledger-preflight",
                ExternalId=str(workspace), DurationSeconds=900,
            )["Credentials"]
            session = boto3.Session(
                aws_access_key_id=role["AccessKeyId"], aws_secret_access_key=role["SecretAccessKey"],
                aws_session_token=role["SessionToken"], region_name=config.region,
            )
            endpoint = None
            source = "customer-owned AWS role"
        add("Credentials", "pass", f"Connected using the {source}; credentials are not retained.")
    except ValueError as error:
        add("Credentials", "fail", str(error))
        return {"ok": False, "readOnly": True, "checks": checks}
    except (ClientError, BotoCoreError, KeyError, OSError) as error:
        add("Credentials", "fail", detail_for(error, "role assumption"))
        return {"ok": False, "readOnly": True, "checks": checks}

    s3 = s3_client(region=config.region, endpoint=endpoint, session=session)
    try:
        versioning = s3.get_bucket_versioning(Bucket=config.scope.bucket).get("Status", "Unversioned")
        if versioning == "Enabled":
            add("Bucket versioning", "pass", "Versioning is enabled.")
        elif versioning == "Suspended":
            add("Bucket versioning", "warning",
                "Versioning is suspended. Existing versions remain inspectable, but new writes may not preserve history.")
        else:
            add("Bucket versioning", "warning",
                "Versioning is not enabled; historical object versions may not be available to inspect.")
    except (ClientError, BotoCoreError, OSError) as error:
        add("Bucket versioning", "fail", detail_for(error, "GetBucketVersioning"))

    try:
        lifecycle = s3.get_bucket_lifecycle_configuration(Bucket=config.scope.bucket)
        enabled_rules = [rule for rule in lifecycle.get("Rules", []) if rule.get("Status") == "Enabled"]
        projection = lifecycle_projection(enabled_rules, config.scope.prefix)
        overlapping = projection["overlappingRules"]
        if overlapping:
            add("Lifecycle context", "warning",
                f"{overlapping} enabled lifecycle rule(s) may affect this prefix. Tags and sizes were not checked; "
                "verify whether processing is pending before relying on cleanup estimates.")
        elif enabled_rules:
            add("Lifecycle context", "pass", "Enabled lifecycle rules have prefixes outside the configured scope.")
        else:
            add("Lifecycle context", "pass", "No enabled bucket lifecycle rules were returned.")
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "NoSuchLifecycleConfiguration":
            add("Lifecycle context", "pass", "The bucket has no lifecycle configuration.")
        else:
            add("Lifecycle context", "warning",
                "Lifecycle configuration could not be read. Check s3:GetLifecycleConfiguration or verify rules separately.")
    except (BotoCoreError, OSError):
        add("Lifecycle context", "warning", "Lifecycle configuration could not be read. Verify rules separately.")

    try:
        lock = s3.get_object_lock_configuration(Bucket=config.scope.bucket).get("ObjectLockConfiguration", {})
        if lock.get("ObjectLockEnabled") == "Enabled":
            add("Object Lock context", "warning",
                "Bucket Object Lock is enabled. Verify per-version retention and legal holds before any cleanup; "
                "this check does not establish individual version eligibility.")
        else:
            add("Object Lock context", "pass", "The bucket configuration did not report Object Lock enabled.")
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "ObjectLockConfigurationNotFoundError":
            add("Object Lock context", "pass", "No bucket Object Lock configuration was returned.")
        else:
            add("Object Lock context", "warning",
                "Object Lock configuration could not be read. Check s3:GetBucketObjectLockConfiguration "
                "or verify retention and legal holds separately.")
    except (BotoCoreError, OSError):
        add("Object Lock context", "warning", "Object Lock configuration could not be read. Verify retention separately.")

    try:
        listing = s3.list_object_versions(Bucket=config.scope.bucket, Prefix=config.scope.prefix, MaxKeys=100)
        add("Scoped version inventory", "pass", "The role can list object versions at the configured prefix.")
        if projection:
            projection["sample"] = lifecycle_sample(projection, listing.get("Versions", []), datetime.now(UTC),
                                                     listing.get("DeleteMarkers", []))
            projection["sample"]["listingTruncated"] = bool(listing.get("IsTruncated"))
    except (ClientError, BotoCoreError, OSError) as error:
        add("Scoped version inventory", "fail", detail_for(error, "ListBucketVersions"))

    metadata_uris = list(dict.fromkeys(config.metadata))
    metadata_uri = next(iter(metadata_uris), None)
    glue_results = []
    if config.catalog:
        try:
            if not config.namespaces:
                raise ValueError("Select at least one Glue namespace")
            glue = session.client("glue", config=CLIENT_CONFIG)
            truncated = []
            unmatched = []
            for namespace in config.namespaces:
                token = None
                found = False
                for _ in range(10):
                    args = {"CatalogId": config.catalog, "DatabaseName": namespace, "MaxResults": 100}
                    if token:
                        args["NextToken"] = token
                    response = glue.get_tables(**args)
                    for table in response.get("TableList", []):
                        uri = table.get("Parameters", {}).get("metadata_location")
                        if not uri:
                            continue
                        try:
                            bucket, key = location(uri)
                        except ValueError:
                            continue
                        if bucket == config.scope.bucket and key.startswith(config.scope.prefix):
                            glue_results.append(uri)
                            found = True
                    token = response.get("NextToken")
                    if not token:
                        break
                if token:
                    truncated.append(namespace)
                if not found:
                    unmatched.append(namespace)
            if metadata_uri is None:
                metadata_uri = next(iter(glue_results), None)
                metadata_uris = list(dict.fromkeys(glue_results))
            add("Glue catalog", "pass", "The role can read the selected Glue namespaces. "
                "Only metadata inside the configured prefix is eligible for the object read check.")
            if truncated:
                add("Glue discovery coverage", "warning",
                    "Preflight reached its 1,000-table limit in one or more namespaces. "
                    "A full capture must independently establish ownership and coverage.")
            if unmatched:
                add("Glue scope matches", "warning",
                    "No in-prefix metadata was found in the bounded search for one or more selected namespaces. "
                    "Confirm namespace selection and table locations before scanning.")
        except ValueError as error:
            add("Glue catalog", "fail", str(error))
        except (ClientError, BotoCoreError, OSError) as error:
            add("Glue catalog", "fail", detail_for(error, "GetTables"))

    if not metadata_uris and metadata_uri:
        metadata_uris = [metadata_uri]
    if metadata_uri is None:
        add("Iceberg metadata", "warning",
            "No in-scope metadata object was supplied or found in the bounded Glue search; "
            "add a current metadata URI to verify object reads.")
    else:
        verified = 0
        failure = None
        for uri in metadata_uris[:10]:
            try:
                bucket, key = location(uri)
                if bucket != config.scope.bucket or not key.startswith(config.scope.prefix):
                    raise ValueError("The metadata URI must be inside the configured bucket prefix")
                response = s3.get_object(Bucket=bucket, Key=key, Range="bytes=0-0")
                body = response["Body"]
                try:
                    if len(body.read(1)) != 1:
                        raise ValueError("The selected metadata object is empty")
                finally:
                    body.close()
                verified += 1
            except ValueError as error:
                failure = str(error)
                break
            except (ClientError, BotoCoreError, OSError) as error:
                failure = detail_for(error, "GetObject metadata")
                break
        if failure:
            add("Iceberg metadata", "fail", f"Read {verified} of {len(metadata_uris)} selected objects. {failure}")
        else:
            add("Iceberg metadata", "pass",
                f"Bounded reads succeeded for {verified} of {len(metadata_uris)} selected metadata objects.")
        if len(metadata_uris) > 10:
            add("Metadata sample coverage", "warning",
                "Preflight checks at most 10 metadata objects. Remaining objects require a full capture.")

    return {"ok": all(item["status"] != "fail" for item in checks), "readOnly": True, "checks": checks,
            "lifecycleProjection": projection}
