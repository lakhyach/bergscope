import json
import urllib.error
from argparse import Namespace
from pathlib import Path
from uuid import uuid4

import pytest
from iceberg_ledger import cli
from iceberg_ledger.signing import key_from_env, sign


class Response:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, _limit):
        return self.payload


def args_for(path):
    return Namespace(
        workspace=str(uuid4()), wait_seconds=30, api_url="https://bergscope.com/api",
        out=str(path), force=False,
    )


def test_submit_captures_locally_uploads_once_and_saves_verified_report(monkeypatch, tmp_path, capsys):
    workspace = str(uuid4())
    args = args_for(tmp_path / "customer-report.json")
    args.workspace = workspace
    report = sign({"verdict": "Observed", "summary": {"findings": 0}}, key_from_env())
    requests = []

    class Opener:
        def open(self, request, timeout):
            requests.append((request, timeout))
            if request.get_method() == "POST":
                assert request.full_url.endswith(f"/workspaces/{workspace}/scans/bundle")
                assert request.get_header("Content-type") == "application/zip"
                assert request.data == b"metadata-only-zip"
                return Response({"id": str(uuid4()), "status": "queued"})
            return Response({"status": "completed", "report": report})

    monkeypatch.setenv("BERGSCOPE_API_KEY", "il_workspace-test-key")
    monkeypatch.setattr(cli, "from_s3", lambda _args: b"metadata-only-zip")
    monkeypatch.setattr(cli.urllib.request, "build_opener", lambda *_handlers: Opener())
    monkeypatch.setattr(cli.time, "sleep", lambda _seconds: None)

    assert cli.submit_capture(args) == 0
    saved = json.loads(Path(args.out).read_text(encoding="utf-8"))
    assert saved["fingerprint"] == report["fingerprint"]
    assert len(requests) == 2
    assert all(request.get_header("Authorization") == "Bearer il_workspace-test-key" for request, _ in requests)
    assert "completed; verified report saved" in capsys.readouterr().err


def test_submit_requires_a_scoped_workspace_key_before_capture(monkeypatch, tmp_path):
    args = args_for(tmp_path / "report.json")
    called = False

    def capture(_args):
        nonlocal called
        called = True
        return b"bundle"

    monkeypatch.delenv("BERGSCOPE_API_KEY", raising=False)
    monkeypatch.setattr(cli, "from_s3", capture)
    with pytest.raises(ValueError, match="scans:create and scans:read"):
        cli.submit_capture(args)
    assert not called


def test_submit_rejects_untrusted_issuer_before_saving(monkeypatch, tmp_path):
    import base64

    args = args_for(tmp_path / "report.json")
    args.trusted_key = base64.b64encode(b"x" * 32).decode()
    report = sign({"verdict": "Observed"}, key_from_env())

    class Opener:
        def open(self, request, timeout):
            return Response({"id": str(uuid4())} if request.get_method() == "POST" else
                            {"status": "completed", "report": report})

    monkeypatch.setenv("BERGSCOPE_API_KEY", "test")
    monkeypatch.setattr(cli, "from_s3", lambda _: b"bundle")
    monkeypatch.setattr(cli.urllib.request, "build_opener", lambda *_: Opener())
    with pytest.raises(RuntimeError, match="signature could not be verified"):
        cli.submit_capture(args)
    assert not Path(args.out).exists()


def test_submit_rejects_invalid_trust_key_before_capture(monkeypatch, tmp_path):
    args = args_for(tmp_path / "report.json")
    args.trusted_key = "invalid!"
    monkeypatch.setenv("BERGSCOPE_API_KEY", "test")
    monkeypatch.setattr(cli, "from_s3", lambda _: pytest.fail("capture must not start"))
    with pytest.raises(ValueError, match="32-byte"):
        cli.submit_capture(args)


@pytest.mark.parametrize("url", [
    "http://bergscope.com/api", "https://user:pass@bergscope.com/api",
    "https://bergscope.com/api?token=secret", "https://bergscope.com/api#fragment",
])
def test_api_base_rejects_insecure_or_credential_bearing_urls(url):
    with pytest.raises(ValueError):
        cli._api_base(url)


def test_submit_refuses_to_overwrite_a_report_without_force(tmp_path, monkeypatch):
    output = tmp_path / "report.json"
    output.write_text("keep", encoding="utf-8")
    args = args_for(output)
    monkeypatch.setenv("BERGSCOPE_API_KEY", "il_workspace-test-key")
    monkeypatch.setattr(cli, "from_s3", lambda _args: pytest.fail("must not capture before overwrite check"))
    with pytest.raises(ValueError, match="--force"):
        cli.submit_capture(args)
    assert output.read_text(encoding="utf-8") == "keep"


def test_submit_reports_uncertain_acceptance_after_one_keyed_retry(monkeypatch, tmp_path):
    args = args_for(tmp_path / "report.json")
    attempts = []

    class InterruptedUpload:
        def open(self, _request, timeout):
            attempts.append(timeout)
            raise urllib.error.URLError("connection reset")

    monkeypatch.setenv("BERGSCOPE_API_KEY", "il_workspace-test-key")
    monkeypatch.setattr(cli, "from_s3", lambda _args: b"metadata-only-zip")
    monkeypatch.setattr(cli.urllib.request, "build_opener", lambda *_handlers: InterruptedUpload())
    with pytest.raises(RuntimeError, match="Check workspace run history before retrying"):
        cli.submit_capture(args)
    assert attempts == [120, 120]
    assert not Path(args.out).exists()


def test_submit_retries_with_same_idempotency_key(monkeypatch, tmp_path):
    args = args_for(tmp_path / "report.json")
    report = sign({"verdict": "Observed"}, key_from_env())
    posts = []

    class Opener:
        def open(self, request, timeout):
            if request.get_method() == "POST":
                posts.append((request.get_header("Idempotency-key"), request.data))
                if len(posts) == 1:
                    raise urllib.error.URLError("connection reset")
                return Response({"id": str(uuid4())})
            return Response({"status": "completed", "report": report})

    monkeypatch.setenv("BERGSCOPE_API_KEY", "test")
    monkeypatch.setattr(cli, "from_s3", lambda _: b"bundle")
    monkeypatch.setattr(cli.urllib.request, "build_opener", lambda *_: Opener())
    assert cli.submit_capture(args) == 0
    assert len(posts) == 2 and posts[0] == posts[1] and posts[0][0]


def test_submit_passes_validated_analysis_options(monkeypatch, tmp_path):
    args = args_for(tmp_path / "report.json")
    options = tmp_path / "options.json"
    options.write_text('{"rates":{"STANDARD":"0.04"},"minimum_age_hours":72}', encoding="utf-8")
    args.options = str(options)
    report = sign({"verdict": "Observed"}, key_from_env())

    class Opener:
        def open(self, request, timeout):
            if request.get_method() == "POST":
                header = json.loads(request.get_header("X-bergscope-analysis-options"))
                assert header["minimum_age_hours"] == 72
                assert header["rates"]["STANDARD"] == "0.04"
                return Response({"id": str(uuid4())})
            return Response({"status": "completed", "report": report})

    monkeypatch.setenv("BERGSCOPE_API_KEY", "test")
    monkeypatch.setattr(cli, "from_s3", lambda _: b"bundle")
    monkeypatch.setattr(cli.urllib.request, "build_opener", lambda *_: Opener())
    assert cli.submit_capture(args) == 0


def test_submit_never_saves_a_report_with_an_invalid_signature(monkeypatch, tmp_path):
    args = args_for(tmp_path / "invalid-report.json")
    report = sign({"verdict": "Observed"}, key_from_env())
    report["payload"]["verdict"] = "Tampered"

    class Opener:
        def __init__(self):
            self.calls = 0

        def open(self, _request, timeout):
            self.calls += 1
            if self.calls == 1:
                return Response({"id": str(uuid4())})
            return Response({"status": "completed", "report": report})

    opener = Opener()
    monkeypatch.setenv("BERGSCOPE_API_KEY", "il_workspace-test-key")
    monkeypatch.setattr(cli, "from_s3", lambda _args: b"metadata-only-zip")
    monkeypatch.setattr(cli.urllib.request, "build_opener", lambda *_handlers: opener)
    monkeypatch.setattr(cli.time, "sleep", lambda _seconds: None)
    with pytest.raises(RuntimeError, match="signature could not be verified"):
        cli.submit_capture(args)
    assert not Path(args.out).exists()


def test_fetch_resumes_with_get_only(monkeypatch, tmp_path):
    workspace, run = uuid4(), uuid4()
    output = tmp_path / "report.json"
    report = sign({"verdict": "Observed"}, key_from_env())
    requests = []

    class Opener:
        def open(self, request, timeout):
            requests.append(request)
            return Response({"status": "completed", "report": report})

    monkeypatch.setenv("BERGSCOPE_API_KEY", "test")
    monkeypatch.setattr(cli, "from_s3", lambda _: pytest.fail("fetch must not capture"))
    monkeypatch.setattr(cli.urllib.request, "build_opener", lambda *_: Opener())
    monkeypatch.setattr(cli.sys, "argv", ["iceberg-ledger", "fetch", "--workspace", str(workspace),
                                         "--run", str(run), "--out", str(output)])
    assert cli.main() == 0
    assert len(requests) == 1 and requests[0].get_method() == "GET"
    assert requests[0].full_url.endswith(f"/workspaces/{workspace}/scans/{run}")
    assert json.loads(output.read_text(encoding="utf-8"))["fingerprint"] == report["fingerprint"]
