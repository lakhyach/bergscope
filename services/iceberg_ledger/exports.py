import csv
import io
from html import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def findings_csv(report):
    """Export observed findings for review, neutralizing spreadsheet formulas."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["report_fingerprint", "path", "version", "bytes", "category", "eligible_estimate", "monthly_usd"])

    def cell(value):
        if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@"))
                                       or value.startswith(("\t", "\r", "\n"))):
            return "'" + value
        return value

    for finding in report["payload"]["findings"]:
        writer.writerow([cell(value) for value in (report["fingerprint"], finding["path"], finding["version"],
                         finding["bytes"], finding["category"], finding["eligibleEstimate"], finding["monthlyUsd"])])
    return output.getvalue()


def estimate_notes(payload):
    options = payload.get("options") or {}
    summary = payload["summary"]
    notes = ["Storage estimates exclude request, retrieval, transition, and early-deletion charges."]
    if "minimum_age_hours" in options:
        notes.append(f"Candidate objects must meet the configured {options['minimum_age_hours']}-hour age window.")
    if options.get("lifecycle_pending"):
        notes.append("Lifecycle processing was marked pending at capture. Review the engine version before using estimates.")
    if summary.get("unpricedBytes", 0):
        notes.append(f"{summary['unpricedBytes']:,} candidate bytes have no configured storage rate and are excluded from cost.")
        if summary["unpricedBytes"] >= summary.get("wastedBytes", 0):
            notes.append("No candidate storage classes have a configured rate. The displayed USD total is unavailable as a savings estimate.")
        else:
            notes.append("The displayed USD total is a partial estimate covering priced candidates only.")
    return notes


def estimate_display(summary):
    if summary.get("unpricedBytes", 0) and summary["unpricedBytes"] >= summary.get("wastedBytes", 0):
        return "Unavailable (candidate storage rates missing)"
    return f"USD {summary['monthlyUsd']}" + (" (partial)" if summary.get("unpricedBytes") else "")


def html_workpaper(report):
    payload = report["payload"]
    summary = payload["summary"]
    rows = "".join(
        f"<tr><td>{escape(item['path'])}</td><td>{escape(item['status'])}</td><td>{escape(item['reason'])}</td></tr>"
        for item in payload["proof"]
    )
    findings = "".join(
        f"<tr><td>{escape(item['path'])}</td><td>{escape(item['version'])}</td>"
        f"<td>{item['bytes']:,}</td><td>{escape(item['category'])}</td></tr>"
        for item in payload["findings"]
    )
    issues = "".join(f"<li>{escape(value)}</li>" for value in payload["coverageIssues"])
    notes = "".join(f"<li>{escape(value)}</li>" for value in estimate_notes(payload))
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Bergscope Workpaper</title>
<style>body{{font:16px system-ui;margin:3rem auto;max-width:90rem;padding:0 2rem;color:#142425}}
th,td{{text-align:left;padding:.5rem;border-bottom:1px solid #abc;overflow-wrap:anywhere}}
code{{overflow-wrap:anywhere}}h1{{font-size:2.6rem}}</style>
<h1>Retention &amp; storage workpaper</h1><h2>{escape(payload["verdict"])}</h2>
<p>Scope: {escape(payload["scope"]["bucket"] + "/" + payload["scope"]["prefix"])}</p>
<p>Selector: {escape(payload["selector"])} · Provenance: {escape(payload["source"])}</p>
<p>Captured: {escape(payload["capturedAt"])} · Signed: {escape(report["issuedAt"])}</p>
<p>Estimated recoverable storage: {summary["wastedBytes"]:,} bytes.
Estimated monthly storage charge: {escape(estimate_display(summary))}.</p>
<p>Fingerprint: <code>{escape(report["fingerprint"])}</code></p>
<p>Evidence is bounded by the supplied baseline, declared ownership, and observed object versions.
Use the JSON envelope to verify the signature or replay the bundle.</p>
<h3>Coverage issues</h3><ul>{issues or "<li>None reported within declared scope</li>"}</ul>
<h3>Estimate assumptions</h3><ul>{notes}</ul>
<h3>Deletion targets</h3><table><tr><th>Object</th><th>Verdict</th><th>Reason</th></tr>{rows}</table>
<h3>Storage findings</h3><table><tr><th>Object</th><th>Version</th><th>Bytes</th><th>Class</th></tr>{findings}</table>
</html>"""


def pdf_page(title, lines):
    output = io.BytesIO()
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#183c36")
    story = [Paragraph(escape(title), styles["Title"]), Spacer(1, 14)]
    for line in lines:
        story.extend([Paragraph(escape(str(line)), styles["BodyText"]), Spacer(1, 8)])
    SimpleDocTemplate(output, pagesize=A4, title=title).build(story)
    return output.getvalue()


def pdf_workpaper(report):
    payload = report["payload"]
    scope = payload["scope"]
    summary = payload["summary"]
    return pdf_page("Bergscope / Executive workpaper", [
        payload["verdict"], f"Scope: {scope['bucket']}/{scope['prefix']}", f"Selector: {payload['selector']}",
        f"Provenance: {payload['source']}", f"Captured: {payload['capturedAt']}", f"Signed: {report['issuedAt']}",
        f"Estimated recoverable bytes: {summary['wastedBytes']:,}",
        f"Estimated monthly storage charge: {estimate_display(summary)}",
        f"Storage findings: {summary['findings']:,} | Deletion targets: {summary['proofTargets']:,}",
        f"SHA-256: {report['fingerprint']}",
        "Coverage: " + ("; ".join(payload["coverageIssues"]) or "Declared scope observed"),
        *estimate_notes(payload),
        "Use the signed JSON and original metadata bundle for file-level evidence and repeatable analysis.",
    ])
