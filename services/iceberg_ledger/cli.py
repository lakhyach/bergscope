import argparse
import json
import os
import sys
from pathlib import Path

import boto3

from .bundle import Root, Selection, read_bundle
from .connectors import CLIENT_CONFIG, capture_bundle, glue_roots, s3_client
from .engine import analyze
from .model import AnalysisOptions, Scope
from .signing import key_from_env, sign, verify


def from_s3(args):
    scope = Scope(bucket=args.bucket, prefix=args.prefix)
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    s3 = s3_client(endpoint=args.endpoint, session=session)
    check = None
    if args.catalog:
        if not args.namespace:
            raise ValueError("At least one Glue namespace is required")
        glue = session.client("glue", config=CLIENT_CONFIG)

        def check():
            return glue_roots(glue, args.catalog, args.namespace, scope)
        roots = check()
    else:
        roots = [Root.from_location(uri, "manual", i) for i, uri in enumerate(args.metadata)]
    roots += [Root.from_location(uri, "baseline", i, baseline=True)
              for i, uri in enumerate(args.baseline)]
    targets = Path(args.targets).read_text(encoding="utf-8").splitlines() if args.targets else []
    selection = Selection.model_validate_json(args.select) if args.select else None
    return capture_bundle(s3, scope, roots, targets=[line.strip() for line in targets if line.strip()],
                          ownership_complete=args.attest_complete, root_check=check, selection=selection,
                          confirmed_empty=args.no_active_tables, source="Live S3-compatible" if args.endpoint else "Live AWS")


def print_json(value, output=None):
    encoded = json.dumps(value, ensure_ascii=True, indent=2) + "\n"
    if output:
        Path(output).write_text(encoded, encoding="utf-8")
    else:
        print(encoded, end="")


def main():
    parser = argparse.ArgumentParser(prog="iceberg-ledger")
    parser.add_argument("--demo", nargs="?", const="polaris", choices=["polaris", "versioning", "clean"],
                        help="run a synthetic scan offline without AWS credentials (default: polaris)")
    modes = parser.add_subparsers(dest="command")
    for name in ("capture", "scan"):
        mode = modes.add_parser(name, help="Read-only S3 or MinIO acquisition")
        mode.add_argument("--bucket", required=True)
        mode.add_argument("--prefix", required=True)
        mode.add_argument("--metadata", action="append", default=[])
        mode.add_argument("--baseline", action="append", default=[])
        mode.add_argument("--targets", help="Text file of explicit S3 URIs")
        mode.add_argument("--select", help='JSON baseline selector, e.g. {"partition":{"day":"2026-10-01"}}')
        mode.add_argument("--catalog", help="Glue catalog account ID")
        mode.add_argument("--namespace", action="append", default=[])
        mode.add_argument("--profile")
        mode.add_argument("--region", default="us-east-1")
        mode.add_argument("--endpoint", help="Custom MinIO endpoint for this local CLI only")
        mode.add_argument("--attest-complete", action="store_true",
                          help="Attest all live table owners are included for this exclusive prefix")
        mode.add_argument("--no-active-tables", action="store_true", help="Confirm a completely dropped scope")
        mode.add_argument("--out", required=name == "capture")
        if name == "scan":
            mode.add_argument("--fail-on", choices=["leak", "inconclusive", "any"])
    audit = modes.add_parser("audit", help="Inspect a captured metadata-only bundle offline")
    audit.add_argument("bundle")
    audit.add_argument("--out")
    audit.add_argument("--fail-on", choices=["leak", "inconclusive", "any"])
    check = modes.add_parser("verify", help="Check an exported report signature offline")
    check.add_argument("report")
    check.add_argument("--trusted-key", help="Expected base64 Ed25519 issuer key")
    replay = modes.add_parser("replay", help="Verify and reproduce a report against its original capture")
    replay.add_argument("report")
    replay.add_argument("bundle")
    sample = modes.add_parser("sample", help="Write a synthetic metadata-only bundle")
    sample.add_argument("scenario", choices=["polaris", "versioning", "clean"])
    sample.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        if args.demo:
            from .demo import demo_bundle
            result = analyze(read_bundle(demo_bundle(args.demo)), AnalysisOptions())
            if "REPORT_SIGNING_KEY" in os.environ:
                result = sign(result, key_from_env())
            print_json({"scenario": args.demo, "verdict": result["verdict"],
                        "wastedBytes": result["summary"]["wastedBytes"],
                        "coverageIssues": len(result["coverageIssues"]),
                        "fingerprint": result.get("fingerprint", "not-signed-in-local-demo")})
            return 0
        if not args.command:
            parser.error("choose a command or try --demo")
        if args.command in {"verify", "replay"}:
            import base64

            report = json.loads(Path(args.report).read_bytes())
            expected_key = getattr(args, "trusted_key", None)
            keys = [base64.b64decode(expected_key, validate=True)] if expected_key else []
            result = verify(report, keys)
            accepted = result["valid"] and (not keys or result["trustedIssuer"])
            if args.command == "replay" and accepted:
                payload = report["payload"]
                bundle = read_bundle(Path(args.bundle).read_bytes())
                replayed = analyze(bundle, AnalysisOptions.model_validate(payload["options"]))
                accepted = result["reproduced"] = replayed == payload
            print_json(result)
            return 0 if accepted else 1
        if args.command == "sample":
            from .demo import demo_bundle
            Path(args.out).write_bytes(demo_bundle(args.scenario))
            return 0
        data = Path(args.bundle).read_bytes() if args.command == "audit" else from_s3(args)
        if args.command == "capture":
            Path(args.out).write_bytes(data)
        else:
            result = analyze(read_bundle(data), AnalysisOptions())
            leak = bool(result["summary"]["wastedBytes"] or result["verdict"] == "Retained / Leaked")
            incomplete = bool(result["coverageIssues"] or any(
                row["status"].startswith("Inconclusive") for row in result["proof"]
            ))
            if "REPORT_SIGNING_KEY" in os.environ:
                result = sign(result, key_from_env())
            print_json(result, args.out)
            if args.fail_on in {"leak", "any"} and leak:
                return 3
            if args.fail_on in {"inconclusive", "any"} and incomplete:
                return 4
        return 0
    except (ValueError, OSError, RuntimeError) as error:
        print(f"iceberg-ledger: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
