import csv
import io
import json
from collections import defaultdict
from decimal import Decimal
from html import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def spreadsheet_cell(value):
    """Prevent untrusted object names from being interpreted as formulas."""
    if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@"))
                                   or value.startswith(("\t", "\r", "\n"))):
        return "'" + value
    return value


def comparison_csv(comparison):
    """Export a derived comparison with its source fingerprints for review."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    headers = ["baseline_fingerprint", "later_fingerprint", "change", "path", "version",
                     "before_category", "after_category", "before_bytes", "after_bytes",
                     "before_eligible", "after_eligible", "before_storage_class", "after_storage_class",
                     "before_monthly_usd", "after_monthly_usd",
                     "before_billable_bytes", "after_billable_bytes", "before_latest", "after_latest",
                     "before_eligibility_reasons", "after_eligibility_reasons"]
    writer.writerow(headers)
    if not comparison["findingChanges"]["rows"]:
        # Preserve provenance even when both captures contain identical findings.
        writer.writerow([comparison["before"], comparison["after"], "no finding changes", *([""] * (len(headers) - 3))])
    for row in comparison["findingChanges"]["rows"]:
        before, after = row["before"] or {}, row["after"] or {}
        writer.writerow(map(spreadsheet_cell, (
            comparison["before"], comparison["after"], row["change"], row["path"], row["version"],
            before.get("category"), after.get("category"), before.get("bytes"), after.get("bytes"),
            before.get("eligibleEstimate"), after.get("eligibleEstimate"),
            before.get("storageClass"), after.get("storageClass"),
            before.get("monthlyUsd"), after.get("monthlyUsd"),
            before.get("billableBytes"), after.get("billableBytes"), before.get("latest"), after.get("latest"),
            "; ".join(before.get("eligibilityReasons") or []), "; ".join(after.get("eligibilityReasons") or []))))
    return output.getvalue()


def proof_comparison_csv(comparison):
    """Export target verdict changes with both signed report fingerprints."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["baseline_fingerprint", "later_fingerprint", "path", "before_status", "after_status",
                     "before_reason", "after_reason"])
    if not comparison["proofChanges"]["rows"]:
        writer.writerow([comparison["before"], comparison["after"], "", "No target changes", "", "", ""])
    for row in comparison["proofChanges"]["rows"]:
        before, after = row["before"] or {}, row["after"] or {}
        writer.writerow(map(spreadsheet_cell, (comparison["before"], comparison["after"], row["path"],
            before.get("status", "Not requested"), after.get("status", "Not requested"),
            before.get("reason"), after.get("reason"))))
    return output.getvalue()


def class_comparison_csv(comparison):
    """Export candidate bytes and pricing coverage with both source fingerprints."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["baseline_fingerprint", "later_fingerprint", "storage_class",
                     "before_candidate_bytes", "after_candidate_bytes", "delta_bytes",
                     "before_unpriced_bytes", "after_unpriced_bytes"])
    if not comparison["storageClassChanges"]:
        writer.writerow([comparison["before"], comparison["after"], "No candidate classes", "", "", "", "", ""])
    for row in comparison["storageClassChanges"]:
        writer.writerow(map(spreadsheet_cell, (comparison["before"], comparison["after"], row["storageClass"],
            row["before"]["bytes"], row["after"]["bytes"], row["deltaBytes"],
            row["before"]["unpricedBytes"], row["after"]["unpricedBytes"])))
    return output.getvalue()


def policy_comparison_csv(comparison):
    """Export observed policy changes with explicit missing-value markers."""
    import json

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["baseline_fingerprint", "later_fingerprint", "table", "section", "setting",
                     "before_present", "after_present", "before_value", "after_value"])
    if not comparison["policyChanges"]:
        writer.writerow([comparison["before"], comparison["after"], "", "", "No policy changes", "", "", "", ""])
    for row in comparison["policyChanges"]:
        writer.writerow(map(spreadsheet_cell, (
            comparison["before"], comparison["after"], row["table"], row["section"], row["name"],
            row["beforePresent"], row["afterPresent"],
            json.dumps(row["before"], sort_keys=True) if row["beforePresent"] else "",
            json.dumps(row["after"], sort_keys=True) if row["afterPresent"] else "")))
    return output.getvalue()


def lineage_comparison_csv(comparison):
    """Export all observed reference changes with both signed fingerprints."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["baseline_fingerprint", "later_fingerprint", "change", "table", "snapshot",
                     "kind", "via", "metadata", "path"])
    if not comparison["lineageChanges"]["rows"]:
        writer.writerow([comparison["before"], comparison["after"], "No lineage changes", "", "", "", "", "", ""])
    for row in comparison["lineageChanges"]["rows"]:
        writer.writerow(map(spreadsheet_cell, (comparison["before"], comparison["after"], row["change"],
                         row["table"], row["snapshot"], row["kind"], row["via"], row["metadata"], row["path"])))
    return output.getvalue()


def lineage_csv(report, path=None):
    """Export captured reference edges, optionally for one exact object path."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["report_fingerprint", "captured_at", "table", "snapshot", "kind", "via", "metadata", "path"])
    payload = report["payload"]
    for edge in sorted(payload["lineage"], key=lambda e: (
        e["table"], e["snapshot"], e["path"], e["kind"], e["via"], e["metadata"]
    )):
        if path is not None and edge["path"] != path:
            continue
        writer.writerow(map(spreadsheet_cell, (
            report["fingerprint"], payload.get("capturedAt"), edge["table"], edge["snapshot"],
            edge["kind"], edge["via"], edge["metadata"], edge["path"])))
    return output.getvalue()


def findings_csv(report):
    """Export observed findings for review, neutralizing spreadsheet formulas."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["report_fingerprint", "path", "version", "bytes", "category", "eligible_estimate", "monthly_usd",
                     "storage_class", "billable_bytes", "latest", "eligibility_reasons_json"])

    for finding in report["payload"]["findings"]:
        writer.writerow([spreadsheet_cell(value) for value in (report["fingerprint"], finding["path"], finding["version"],
                         finding["bytes"], finding["category"], finding["eligibleEstimate"],
                         finding.get("monthlyUsd") if finding["eligibleEstimate"] else None,
                         finding.get("storageClass"), finding.get("billableBytes"), finding.get("latest"),
                         json.dumps(finding["eligibilityReasons"], ensure_ascii=False)
                         if "eligibilityReasons" in finding else None)])
    return output.getvalue()


def triage_csv(report):
    """Rank recorded findings for human review without recommending deletion."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["report_fingerprint", "captured_at", "review_priority", "path", "version",
                     "category", "bytes", "storage_class", "eligible_estimate", "monthly_usd",
                     "review_action"])
    payload = report["payload"]
    findings = payload["findings"]
    if not findings:
        writer.writerow([report["fingerprint"], payload.get("capturedAt"), "No findings",
                         "", "", "", "", "", "", "", "Review capture coverage before concluding absence"])
    def priority(item):
        if item.get("eligibleEstimate") is not True:
            return 2
        return 0 if item.get("monthlyUsd") is not None else 1

    def impact(item):
        rank = priority(item)
        return (-Decimal(item["monthlyUsd"]) if rank == 0 else Decimal(0), -item["bytes"],
                item["path"], item["version"])

    for item in sorted(findings, key=lambda f: (priority(f), *impact(f))):
        rank = priority(item)
        action = ("Review references, retention and ownership before external cleanup" if rank == 0 else
                  "Confirm storage-class pricing before estimating cost" if rank == 1 else
                  "Investigate coverage, age and retention constraints before any action")
        writer.writerow(map(spreadsheet_cell, (
            report["fingerprint"], payload.get("capturedAt"), ("Priced candidate", "Unpriced candidate", "Excluded")[rank],
            item["path"], item["version"], item["category"], item["bytes"], item.get("storageClass"),
            item.get("eligibleEstimate"), item.get("monthlyUsd") if rank == 0 else None,
            action + (" · " + "; ".join(item["eligibilityReasons"]) if item.get("eligibilityReasons") else ""))))
    return output.getvalue()


def estimate_notes(payload):
    options = payload.get("options") or {}
    summary = payload["summary"]
    notes = ["Storage estimates exclude request, retrieval, transition, and early-deletion charges."]
    if options.get("rate_unit") in {"GiB", "GB"}:
        notes.append(f"Configured storage rates use USD per {options['rate_unit']}-month.")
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
    durations = {"STANDARD_IA": 30, "ONEZONE_IA": 30, "GLACIER_IR": 90, "GLACIER": 90, "DEEP_ARCHIVE": 180}
    for name in sorted({item.get("storageClass") for item in payload.get("findings", [])
                        if item.get("eligibleEstimate") and item.get("storageClass") in durations}):
        notes.append(f"For AWS S3, {name} has a minimum storage duration of {durations[name]} days. "
                     "Time in the storage class is not established by this report; early deletion charges may apply.")
    return notes


def estimate_display(summary):
    if summary.get("unpricedBytes", 0) and summary["unpricedBytes"] >= summary.get("wastedBytes", 0):
        return "Unavailable (candidate storage rates missing)"
    return f"USD {summary['monthlyUsd']}" + (" (partial)" if summary.get("unpricedBytes") else "")


def estimate_breakdown(payload):
    """Aggregate signed eligible findings by storage class without pricing unknown rates."""
    groups = defaultdict(lambda: {"bytes": 0, "billable": 0, "unpriced": 0, "usd": Decimal(0)})
    for finding in payload.get("findings", []):
        if not finding["eligibleEstimate"]:
            continue
        group = groups[finding.get("storageClass") or "Unknown"]
        group["bytes"] += finding["bytes"]
        group["billable"] += finding.get("billableBytes", finding["bytes"])
        if finding.get("monthlyUsd") is None:
            group["unpriced"] += finding["bytes"]
        else:
            group["usd"] += Decimal(finding["monthlyUsd"])
    return [{"storageClass": name, **values, "usd": format(values["usd"], ".8f")}
            for name, values in sorted(groups.items())]


def capture_context(payload):
    """Describe the signed analysis inputs needed to interpret a workpaper."""
    fields = [("Evidence schema", payload.get("schema")), ("Engine version", payload.get("engine")),
              ("Input bundle SHA-256", payload.get("inputSha256")),
              ("Selection", payload.get("selection")), ("Analysis settings", payload.get("options"))]
    lifecycle = payload.get("lifecycleContext")
    if isinstance(lifecycle, dict):
        fields.extend([
            ("Lifecycle context schema", lifecycle.get("schema")),
            ("Lifecycle provider", lifecycle.get("provider")),
            ("Lifecycle observed at", lifecycle.get("observedAt")),
            ("Inventory captured at", lifecycle.get("inventoryCapturedAt")),
            ("Inventory coverage", lifecycle.get("inventoryCoverage")),
            ("Versioning status", lifecycle.get("versioning")),
            ("Object Lock status", lifecycle.get("objectLock")),
            ("Lifecycle configuration", lifecycle.get("lifecycle")),
            ("Lifecycle interpretation limits", lifecycle.get("limitations")),
        ])
    elif str(payload.get("source", "")).startswith("Offline"):
        fields.append(("Provider lifecycle context", "Not recorded; offline bundles do not include bucket configuration."))
    return [(label, "Not recorded" if value is None else
             json.dumps(value, sort_keys=True, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value))
            for label, value in fields]


def html_workpaper(report):
    payload = report["payload"]
    summary = payload["summary"]
    rows = "".join(
        f"<tr><td>{escape(item['path'])}</td><td>{escape(item['status'])}</td><td>{escape(item['reason'])}</td></tr>"
        for item in payload["proof"]
    )
    findings = "".join(
        f"<tr><td>{escape(item['path'])}</td><td>{escape(item['version'])}</td>"
        f"<td>{item['bytes']:,}</td><td>{escape(item['category'])}</td>"
        f"<td>{escape(str(item.get('storageClass', 'Not recorded')))}</td>"
        f"<td>{'Eligible' if item['eligibleEstimate'] else 'Excluded'}</td>"
        f"<td>{escape(str(item.get('monthlyUsd') or 'Unavailable')) if item['eligibleEstimate'] else 'Excluded'}</td>"
        f"<td>{escape('; '.join(item['eligibilityReasons']) or 'None recorded') if 'eligibilityReasons' in item else 'Not recorded'}</td></tr>"
        for item in payload["findings"]
    )
    issues = "".join(f"<li>{escape(value)}</li>" for value in payload["coverageIssues"])
    dangling = "".join(f"<li><code>{escape(value)}</code></li>" for value in payload.get("danglingReferences", []))
    notes = "".join(f"<li>{escape(value)}</li>" for value in estimate_notes(payload))
    context = "".join(f"<dt>{escape(label)}</dt><dd><code>{escape(value)}</code></dd>"
                      for label, value in capture_context(payload))
    breakdown = "".join(
        f"<tr><td>{escape(row['storageClass'])}</td><td>{row['bytes']:,}</td><td>{row['billable']:,}</td>"
        f"<td>{row['unpriced']:,}</td><td>{'USD ' + row['usd'] if row['bytes'] > row['unpriced'] else 'Unavailable'}</td></tr>"
        for row in estimate_breakdown(payload)
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Bergscope Workpaper</title>
<style>body{{font:16px "Inter Tight",system-ui,sans-serif;margin:3rem auto;max-width:90rem;padding:0 2rem;color:#101a34;background:#f4f3fa}}
h1,h2,h3{{font-family:"Space Grotesk",system-ui,sans-serif;letter-spacing:-.035em;color:#21164a}}
h1{{font-size:2.6rem}}h2{{color:#5836c6}}h3{{margin-top:2rem}}
table{{width:100%;border-collapse:collapse;background:white}}
th,td{{text-align:left;padding:.65rem;border-bottom:1px solid #dcd8ee;overflow-wrap:anywhere}}
th{{background:#eae5ff;color:#382184}}code{{overflow-wrap:anywhere}}
@media print{{body{{background:white;margin:0;padding:0}}thead{{display:table-header-group}}tr{{break-inside:avoid}}}}</style>
<h1>Retention &amp; storage workpaper</h1><h2>{escape(payload["verdict"])}</h2>
<p>Scope: {escape(payload["scope"]["bucket"] + "/" + payload["scope"]["prefix"])}</p>
<p>Selector: {escape(payload["selector"])} · Provenance: {escape(payload["source"])}</p>
<p>Captured: {escape(payload["capturedAt"])} · Signed: {escape(report["issuedAt"])}</p>
<p>Estimated recoverable storage: {summary["wastedBytes"]:,} bytes.
Estimated monthly storage charge: {escape(estimate_display(summary))}.</p>
<p>Fingerprint: <code>{escape(report["fingerprint"])}</code></p>
<h3>Capture context</h3><dl>{context}</dl>
<p>Evidence is bounded by the supplied baseline, declared ownership, and observed object versions.
Use the JSON envelope to verify the signature or replay the bundle.</p>
<p>This HTML rendering is not itself signed. Verify the original JSON envelope against an independently
trusted Bergscope issuer key.</p>
<h3>Coverage issues</h3><ul>{issues or "<li>None reported within declared scope</li>"}</ul>
<h3>Referenced objects without a current version</h3><ul>{dangling or "<li>None reported</li>"}</ul>
<h3>Estimate assumptions</h3><ul>{notes}</ul>
<h3>Eligible cost by storage class</h3><table><tr><th>Class</th><th>Candidate bytes</th><th>Billable bytes</th><th>Unpriced bytes</th><th>Monthly estimate</th></tr>{breakdown}</table>
<h3>Deletion targets</h3><table><tr><th>Object</th><th>Verdict</th><th>Reason</th></tr>{rows}</table>
<h3>Storage findings</h3><table><tr><th>Object</th><th>Version</th><th>Bytes</th><th>Finding</th><th>Storage class</th><th>Estimate eligibility</th><th>Monthly USD</th><th>Eligibility reasons</th></tr>{findings}</table>
</html>"""


def pdf_page(title, lines):
    output = io.BytesIO()
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#5836c6")
    styles["BodyText"].textColor = colors.HexColor("#18213c")
    story = [Paragraph(escape(title), styles["Title"]), Spacer(1, 14)]
    for line in lines:
        story.extend([Paragraph(escape(str(line)), styles["BodyText"]), Spacer(1, 8)])
    SimpleDocTemplate(output, pagesize=A4, title=title).build(story)
    return output.getvalue()


def pdf_workpaper(report):
    payload = report["payload"]
    scope = payload["scope"]
    summary = payload["summary"]
    output = io.BytesIO()
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#5836c6")
    styles["Heading2"].textColor = colors.HexColor("#382184")
    body = ParagraphStyle("EvidenceBody", parent=styles["BodyText"], fontSize=9, leading=12,
                          textColor=colors.HexColor("#18213c"), splitLongWords=True)
    def paragraph(value):
        return Paragraph(escape(str(value)), body)

    story = [Paragraph("Bergscope · Retention &amp; storage workpaper", styles["Title"])]
    lines = [
        payload["verdict"], f"Scope: {scope['bucket']}/{scope['prefix']}", f"Selector: {payload['selector']}",
        f"Provenance: {payload['source']}", f"Captured: {payload['capturedAt']}", f"Signed: {report['issuedAt']}",
        f"Estimated recoverable bytes: {summary['wastedBytes']:,}",
        f"Estimated monthly storage charge: {estimate_display(summary)}",
        f"Storage findings: {summary['findings']:,} | Deletion targets: {summary['proofTargets']:,}",
        f"SHA-256: {report['fingerprint']}",
        ("This PDF rendering is not itself signed. Verify the original JSON envelope against an independently "
         "trusted Bergscope issuer key. The fingerprint identifies the signed envelope contents."),
        "Coverage: " + ("; ".join(payload["coverageIssues"]) or "Declared scope observed"),
        *estimate_notes(payload),
        "Use the signed JSON and original metadata bundle for file-level evidence and repeatable analysis.",
    ]
    for line in lines:
        story.extend([paragraph(line), Spacer(1, 6)])

    story.append(Paragraph("Capture context", styles["Heading2"]))
    for label, value in capture_context(payload):
        story.extend([paragraph(f"{label}: {value}"), Spacer(1, 6)])

    def add_table(title, headers, rows, widths):
        story.append(Paragraph(title, styles["Heading2"]))
        if not rows:
            story.append(paragraph("No entries reported."))
            return
        table = Table([[paragraph(v) for v in row] for row in [headers, *rows]],
                      colWidths=widths, repeatRows=1, splitInRow=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eae5ff")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f3fc")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#b7a7ed")),
        ]))
        story.append(table)

    add_table("Deletion targets", ["Object", "Verdict", "Reason"],
              [[p["path"], p["status"], p["reason"]] for p in payload["proof"]], [190, 105, 190])
    add_table("Eligible cost by storage class", ["Class", "Candidate bytes", "Billable bytes", "Unpriced bytes", "Monthly USD"],
              [[row["storageClass"], f"{row['bytes']:,}", f"{row['billable']:,}", f"{row['unpriced']:,}",
                row["usd"] if row["bytes"] > row["unpriced"] else "Unavailable"]
               for row in estimate_breakdown(payload)], [95, 100, 100, 90, 100])
    add_table("Storage findings", ["Object / version", "Bytes", "Finding / class", "Estimate / reasons"],
              [[f"{f['path']} · {f['version']}", f"{f['bytes']:,}",
                f"{f['category']} · {f.get('storageClass', 'Not recorded')}",
                ((f"USD {f['monthlyUsd']}" if f.get("monthlyUsd") else "Rate unavailable")
                 if f["eligibleEstimate"] else "Excluded") + " · " +
                (("; ".join(f["eligibilityReasons"]) or "No exclusions recorded")
                 if "eligibilityReasons" in f else "Reasons not recorded")]
               for f in payload["findings"]], [185, 65, 120, 115])
    if payload.get("danglingReferences"):
        story.append(Paragraph("Referenced objects without a current version", styles["Heading2"]))
        for path in payload["danglingReferences"]:
            story.extend([paragraph(path), Spacer(1, 5)])

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#5836c6"))
        canvas.drawString(40, 24, "Bergscope | Evidence workpaper")
        canvas.drawRightString(A4[0] - 40, 24, str(doc.page))

    SimpleDocTemplate(output, pagesize=A4, leftMargin=40, rightMargin=40,
                      title="Bergscope retention and storage workpaper").build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
