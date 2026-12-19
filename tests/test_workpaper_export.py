from iceberg_ledger.bundle import read_bundle
from iceberg_ledger.demo import demo_bundle
from iceberg_ledger.engine import analyze
from iceberg_ledger.exports import html_workpaper, pdf_workpaper
from iceberg_ledger.model import AnalysisOptions
from iceberg_ledger.signing import key_from_env, sign
from reportlab import rl_config


def test_workpapers_preserve_provenance_and_evidence(monkeypatch):
    monkeypatch.setattr(rl_config, "pageCompression", 0)
    report = sign(analyze(read_bundle(demo_bundle("polaris")), AnalysisOptions()), key_from_env())
    html = html_workpaper(report)
    assert report["fingerprint"] in html
    assert report["payload"]["source"] in html
    assert "Storage findings" in html
    assert "HTML rendering is not itself signed" in html
    assert "Capture context" in html
    assert report["payload"]["inputSha256"] in html
    assert "Analysis settings" in html
    pdf = pdf_workpaper(report)
    assert pdf.startswith(b"%PDF")
    assert b"Storage findings" in pdf
    assert b"Deletion targets" in pdf
    assert b"PDF rendering is not itself signed" in pdf
    assert b"Capture context" in pdf
    assert report["payload"]["inputSha256"].encode() in pdf
