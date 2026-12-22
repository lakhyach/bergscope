import argparse
import base64
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from uuid import UUID, uuid4

import boto3

from .bundle import Root, Selection, read_bundle
from .compare import compare_reports
from .connectors import CLIENT_CONFIG, capture_bundle, glue_roots, s3_client
from .engine import analyze
from .model import AnalysisOptions, Scope
from .signing import key_from_env, sign, verify, verify_review_packet

MAX_API_RESPONSE = 128 * 1024**2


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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward a workspace bearer token to a redirect target."""

    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class _APIHTTPError(RuntimeError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _api_base(value):
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment):
        raise ValueError("API URL must be an HTTPS origin/path without credentials, query, or fragment")
    if parsed.scheme == "http" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Use HTTPS for a non-local Bergscope API URL")
    return value.rstrip("/")


def _api_request(opener, url, token, *, method="GET", body=None, content_type="application/json", timeout=30,
                 request_key=None, options=None):
    request = urllib.request.Request(
        url, data=body, method=method,
        headers={"Authorization": "Bearer " + token, "Accept": "application/json",
                 "Content-Type": content_type, "User-Agent": "Bergscope-Inspector-CLI/0.1"},
    )
    if request_key:
        request.add_header("Idempotency-Key", str(request_key))
    if options is not None:
        request.add_header("X-Bergscope-Analysis-Options", json.dumps(options, separators=(",", ":")))
    try:
        with opener.open(request, timeout=timeout) as response:
            payload = response.read(MAX_API_RESPONSE + 1)
    except urllib.error.HTTPError as error:
        detail = error.read(2048).decode("utf-8", errors="replace").strip()
        message = f"Bergscope API returned HTTP {error.code}: {detail or error.reason}"
        if error.code == 429 or error.code >= 500:
            raise ConnectionError(message) from None
        raise _APIHTTPError(error.code, message) from None
    except urllib.error.URLError as error:
        raise ConnectionError(f"Could not reach the Bergscope API: {error.reason}") from None
    if len(payload) > MAX_API_RESPONSE:
        raise RuntimeError("Bergscope API response exceeded the 128 MiB client limit")
    try:
        return json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise RuntimeError("Bergscope API returned an invalid JSON response") from None


def submit_capture(args):
    """Capture with the caller's AWS credentials, then submit one bundle to a workspace."""
    token = os.environ.get("BERGSCOPE_API_KEY", "").strip()
    if not token:
        raise ValueError("Set BERGSCOPE_API_KEY to a workspace key with scans:create and scans:read permissions")
    try:
        workspace = str(UUID(args.workspace))
    except ValueError:
        raise ValueError("Workspace must be a valid workspace UUID") from None
    if not 1 <= args.wait_seconds <= 1800:
        raise ValueError("Wait time must be between 1 and 1800 seconds")
    base = _api_base(args.api_url)
    trusted_keys = []
    if getattr(args, "trusted_key", None):
        try:
            key = base64.b64decode(args.trusted_key, validate=True)
            if len(key) != 32:
                raise ValueError
        except ValueError:
            raise ValueError("Expected a base64-encoded 32-byte Ed25519 public key") from None
        trusted_keys.append(key)
    output = Path(args.out)
    if output.exists() and not args.force:
        raise ValueError(f"Output already exists: {output}. Choose another path or pass --force to replace it.")

    options = None
    if getattr(args, "options", None):
        path = Path(args.options)
        if path.stat().st_size > 8192:
            raise ValueError("Analysis options must be 8192 bytes or smaller")
        options = AnalysisOptions.model_validate_json(path.read_bytes()).model_dump(mode="json")
        if len(json.dumps(options, separators=(",", ":"))) > 8192:
            raise ValueError("Normalized analysis options exceed the header size limit")
    print("Capturing metadata with the local AWS credential chain…", file=sys.stderr)
    bundle = from_s3(args)
    opener = urllib.request.build_opener(_NoRedirect)
    endpoint = f"{base}/workspaces/{workspace}/scans/bundle"
    request_key = uuid4()
    print("Uploading the metadata-only bundle to the workspace…", file=sys.stderr)
    try:
        accepted = _api_request(opener, endpoint, token, method="POST", body=bundle,
                                content_type="application/zip", timeout=120, request_key=request_key, options=options)
    except ConnectionError:
        print("Upload response interrupted. Retrying the same bundle with its original request key…", file=sys.stderr)
        try:
            accepted = _api_request(opener, endpoint, token, method="POST", body=bundle,
                                    content_type="application/zip", timeout=120, request_key=request_key, options=options)
        except ConnectionError as error:
            raise RuntimeError(
                f"The upload response was interrupted and the run may have been accepted: {error}. "
                "Check workspace run history before retrying."
            ) from None
    run_id = accepted.get("id") if isinstance(accepted, dict) else None
    try:
        run_id = str(UUID(run_id))
    except (ValueError, TypeError, AttributeError):
        raise RuntimeError("The workspace accepted the upload without returning a valid run ID. Check run history before retrying.") from None

    return wait_for_report(args, workspace, run_id, base, token, trusted_keys, opener, output)


def wait_for_report(args, workspace, run_id, base, token, trusted_keys, opener, output):
    """Retrieve an accepted run using GET only."""
    run_url = f"{base}/workspaces/{workspace}/scans/{run_id}"
    deadline = time.monotonic() + args.wait_seconds
    delay = 2
    last_status = None
    while True:
        try:
            result = _api_request(opener, run_url, token)
            status = result.get("status") if isinstance(result, dict) else None
        except (ConnectionError, RuntimeError) as error:
            # HTTP client errors are permanent; transient network failures are safe to retry on GET.
            if isinstance(error, RuntimeError) or time.monotonic() >= deadline:
                raise RuntimeError(f"Run {run_id} was accepted, but status could not be confirmed: {error}. Check workspace run history before resubmitting.") from None
            status = None
        if status != last_status and status:
            print(f"Workspace run {run_id}: {status}", file=sys.stderr)
            last_status = status
        if status == "completed":
            report = result.get("report")
            verification = verify(report, trusted_keys) if isinstance(report, dict) else {}
            if not verification.get("valid") or (trusted_keys and not verification.get("trustedIssuer")):
                raise RuntimeError(f"Run {run_id} completed, but its report signature could not be verified. The report was not saved.")
            output.parent.mkdir(parents=True, exist_ok=True)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                                 delete=False) as destination:
                    temporary = Path(destination.name)
                    destination.write(json.dumps(report, ensure_ascii=True, indent=2) + "\n")
                if args.force:
                    temporary.replace(output)
                else:
                    os.link(temporary, output)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            print(f"Run {run_id} completed; verified report saved to {output} "
                  f"(fingerprint {report['fingerprint']}).", file=sys.stderr)
            return 0
        if status == "failed":
            message = result.get("error") or "The workspace could not complete this capture."
            raise RuntimeError(f"Run {run_id} failed: {message}. Review the run in the Bergscope workspace.")
        if status not in {None, "queued", "running"}:
            raise RuntimeError(f"Run {run_id} returned an unexpected status. Check workspace run history before retrying.")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError(f"Waited {args.wait_seconds} seconds for run {run_id}. It may still be processing; check workspace run history before resubmitting.")
        time.sleep(min(delay, remaining))
        delay = min(delay + 2, 10)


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
    submit = modes.add_parser(
        "submit", help="Capture from your local AWS identity and submit one metadata-only bundle to a workspace",
    )
    submit.add_argument("--bucket", required=True)
    submit.add_argument("--prefix", required=True)
    submit.add_argument("--metadata", action="append", default=[])
    submit.add_argument("--baseline", action="append", default=[])
    submit.add_argument("--targets", help="Text file of explicit S3 URIs")
    submit.add_argument("--select", help='JSON baseline selector, e.g. {"partition":{"day":"2026-10-01"}}')
    submit.add_argument("--catalog", help="Glue catalog account ID")
    submit.add_argument("--namespace", action="append", default=[])
    submit.add_argument("--profile", help="Local AWS profile; omit to use the standard AWS credential chain")
    submit.add_argument("--region", default="us-east-1")
    submit.add_argument("--endpoint", help="Custom S3-compatible endpoint for this local capture only")
    submit.add_argument("--attest-complete", action="store_true",
                        help="Attest all live table owners are included for this exclusive prefix")
    submit.add_argument("--no-active-tables", action="store_true", help="Confirm a completely dropped scope")
    submit.add_argument("--workspace", required=True, help="Destination Bergscope workspace UUID")
    submit.add_argument("--api-url", default="https://bergscope.com/api", help="Bergscope API base URL")
    submit.add_argument("--wait-seconds", type=int, default=300, help="Maximum report wait (1–1800 seconds)")
    submit.add_argument("--out", required=True, help="Path for the verified signed JSON report")
    submit.add_argument("--force", action="store_true", help="Replace an existing output file")
    submit.add_argument("--trusted-key", help="Require this base64 Ed25519 issuer key before saving the report")
    submit.add_argument("--options", help="JSON file with analysis rates, age window and lifecycle assumptions")
    resume = modes.add_parser("fetch", help="Retrieve and verify an existing workspace run without uploading again")
    resume.add_argument("--workspace", required=True)
    resume.add_argument("--run", required=True)
    resume.add_argument("--api-url", default="https://bergscope.com/api")
    resume.add_argument("--wait-seconds", type=int, default=300)
    resume.add_argument("--out", required=True)
    resume.add_argument("--force", action="store_true")
    resume.add_argument("--trusted-key", help="Require this base64 Ed25519 issuer key")
    audit = modes.add_parser("audit", help="Inspect a captured metadata-only bundle offline")
    audit.add_argument("bundle")
    audit.add_argument("--out")
    audit.add_argument("--fail-on", choices=["leak", "inconclusive", "any"])
    check = modes.add_parser("verify", help="Check a signed report or review packet offline")
    check.add_argument("report")
    check.add_argument("--trusted-key", help="Expected base64 Ed25519 issuer key")
    check.add_argument("--require-signed-review", action="store_true",
                       help="Require a v1.1 packet with authenticated review history")
    triage = modes.add_parser("triage", help="Export a prioritized review queue from trusted signed evidence")
    triage.add_argument("report")
    triage.add_argument("--trusted-key", required=True, help="Expected base64 Ed25519 issuer key")
    replay = modes.add_parser("replay", help="Verify and reproduce a report against its original capture")
    replay.add_argument("report")
    replay.add_argument("bundle")
    compare = modes.add_parser("compare", help="Compare two signed, compatible evidence reports")
    compare.add_argument("before")
    compare.add_argument("after")
    compare.add_argument("--trusted-key", required=True, help="Expected base64 Ed25519 issuer key")
    compare.add_argument("--format", choices=["json", "findings-csv", "proof-csv", "class-csv", "policy-csv", "lineage-csv"], default="json",
                         help="Output format; CSV includes all changes")
    compare.add_argument("--offset", type=int, default=0, help="JSON change offset")
    compare.add_argument("--limit", type=int, default=100, help="JSON rows per change type")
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
        if args.command == "triage":
            from .exports import triage_csv

            key = base64.b64decode(args.trusted_key, validate=True)
            if len(key) != 32:
                raise ValueError("Expected a 32-byte Ed25519 public key")
            path = Path(args.report)
            if path.stat().st_size > 16 * 1024**2:
                raise ValueError("Evidence JSON must be 16 MiB or smaller")
            report = json.loads(path.read_bytes())
            result = verify(report, [key])
            if not result["valid"] or not result["trustedIssuer"]:
                raise ValueError("Report must have a valid signature from the expected issuer")
            sys.stdout.write(triage_csv(report))
            return 0
        if args.command == "compare":
            from .exports import (
                class_comparison_csv,
                comparison_csv,
                lineage_comparison_csv,
                policy_comparison_csv,
                proof_comparison_csv,
            )

            if args.offset < 0 or not 1 <= args.limit <= 400000:
                raise ValueError("Comparison offset must be nonnegative and limit between 1 and 400000")
            if args.format != "json" and (args.offset != 0 or args.limit != 100):
                raise ValueError("CSV exports include all changes; pagination applies to JSON only")
            key = base64.b64decode(args.trusted_key, validate=True)
            if len(key) != 32:
                raise ValueError("Expected a 32-byte Ed25519 public key")
            reports = []
            for path in (Path(args.before), Path(args.after)):
                if path.stat().st_size > 16 * 1024**2:
                    raise ValueError("Evidence JSON must be 16 MiB or smaller")
                reports.append(json.loads(path.read_bytes()))
            limit = args.limit if args.format == "json" else sum(
                len(report["payload"].get(field, [])) for report in reports for field in ("findings", "proof", "lineage"))
            result = compare_reports(*reports, trusted_keys=[key], offset=args.offset, limit=limit)
            if args.format == "json":
                print_json(result)
            else:
                if args.format == "lineage-csv" and result["lineageChanges"]["status"] != "available":
                    raise ValueError("Lineage was not recorded in both captures")
                exporter = {"findings-csv": comparison_csv, "proof-csv": proof_comparison_csv,
                            "class-csv": class_comparison_csv, "policy-csv": policy_comparison_csv,
                            "lineage-csv": lineage_comparison_csv}[args.format]
                sys.stdout.write(exporter(result))
            return 0
        if args.command in {"verify", "replay"}:
            report_path = Path(args.report)
            if report_path.stat().st_size > 16 * 1024**2:
                raise ValueError("Evidence JSON must be 16 MiB or smaller")
            report = json.loads(report_path.read_bytes())
            expected_key = getattr(args, "trusted_key", None)
            keys = [base64.b64decode(expected_key, validate=True)] if expected_key else []
            if keys and len(keys[0]) != 32:
                raise ValueError("Expected a 32-byte Ed25519 public key")
            if args.command == "verify" and isinstance(report, dict) and "schema_version" in report:
                result = verify_review_packet(report, keys)
            else:
                result = verify(report, keys)
            accepted = result["valid"] and (not keys or result["trustedIssuer"])
            if result.get("reviewPacket"):
                if keys and report.get("schema_version") == "1.1":
                    accepted = accepted and result.get("packetTrustedIssuer", False)
                if args.require_signed_review:
                    accepted = accepted and result.get("reviewHistoryAuthenticated", False)
            elif args.command == "verify" and args.require_signed_review:
                accepted = False
            if args.command == "replay" and accepted:
                payload = report["payload"]
                bundle = read_bundle(Path(args.bundle).read_bytes())
                replayed = analyze(bundle, AnalysisOptions.model_validate(payload["options"]),
                                   engine_version=payload["engine"])
                accepted = result["reproduced"] = replayed == payload
            print_json(result)
            return 0 if accepted else 1
        if args.command == "sample":
            from .demo import demo_bundle
            Path(args.out).write_bytes(demo_bundle(args.scenario))
            return 0
        if args.command == "submit":
            return submit_capture(args)
        if args.command == "fetch":
            token = os.environ.get("BERGSCOPE_API_KEY", "").strip()
            if not token:
                raise ValueError("Set BERGSCOPE_API_KEY to a workspace key with scans:read permission")
            workspace, run_id = str(UUID(args.workspace)), str(UUID(args.run))
            if not 1 <= args.wait_seconds <= 1800:
                raise ValueError("Wait time must be between 1 and 1800 seconds")
            base = _api_base(args.api_url)
            keys = []
            if args.trusted_key:
                key = base64.b64decode(args.trusted_key, validate=True)
                if len(key) != 32:
                    raise ValueError("Expected a base64-encoded 32-byte Ed25519 public key")
                keys.append(key)
            output = Path(args.out)
            if output.exists() and not args.force:
                raise ValueError(f"Output already exists: {output}. Choose another path or pass --force to replace it.")
            return wait_for_report(args, workspace, run_id, base, token, keys,
                                   urllib.request.build_opener(_NoRedirect), output)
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
