"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, Box, ChevronDown, Download, FileCode2, GitBranch, Play, ShieldCheck } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { api, Edge, Finding, leaf, number, Report, Scenario, scenarios, usd } from "@/lib/report";
import { trackAnalyticsEvent } from "@/lib/analytics";
import { prioritizeFindings, reviewPriority } from "@/lib/finding-priority";

function Metric({ label, value, note }: { label: string; value: string; note: string }) {
  const reduceMotion = useReducedMotion();
  return <motion.div className="metric" initial={reduceMotion ? false : { opacity: 0, y: 5 }} animate={{ opacity: 1, y: 0 }}
    transition={{ duration: reduceMotion ? 0 : .2, ease: [.2, .75, .25, 1] }}>
    <span>{label}</span><strong>{value}</strong><small>{note}</small>
  </motion.div>;
}

function coverageNextStep(issue: string) {
  const text = issue.toLowerCase();
  if (text.includes("lifecycle")) return "Check the bucket lifecycle rules and processing state, then capture again.";
  if (text.includes("ownership")) return "Confirm every table sharing the prefix is included, or select a dedicated prefix.";
  if (text.includes("inventory") || text.includes("checkpoint")) return "Check version-list permissions and catalog stability, then repeat the capture.";
  if (text.includes("no current version")) return "Check the listed paths against the declared prefix and current object inventory.";
  if (text.includes("baseline")) return "Verify the baseline metadata and requested table or partition selection.";
  if (text.includes("metadata") || text.includes("root") || text.includes("identity"))
    return "Check the table metadata paths, permissions and qualified table identities.";
  return "Review the source metadata and permissions before repeating the capture.";
}

export function ReportView({ report, exportBase }: { report: Report; exportBase: string }) {
  const { payload } = report;
  const reduceMotion = useReducedMotion();
  const [tab, setTab] = useState<"findings" | "lineage" | "proof">("findings");
  const [visible, setVisible] = useState(20);
  const [filter, setFilter] = useState("");
  const [priority, setPriority] = useState(false);
  const [eligibility, setEligibility] = useState("all");
  const [storageClass, setStorageClass] = useState("all");
  const findings = useMemo(() => priority ? prioritizeFindings(payload.findings) : payload.findings, [priority, payload.findings]);
  const storageClasses = useMemo(() => [...new Set(payload.findings.map(item => item.storageClass ?? "Unknown"))].sort(), [payload.findings]);
  const filteredFindings = useMemo(() => findings.filter(item =>
    item.path.toLowerCase().includes(filter.toLowerCase()) &&
    (storageClass === "all" || (item.storageClass ?? "Unknown") === storageClass) &&
    (eligibility === "all" || (eligibility === "eligible" ? item.eligibleEstimate :
      eligibility === "priced" ? item.eligibleEstimate && item.monthlyUsd !== null :
      eligibility === "unpriced" ? item.eligibleEstimate && item.monthlyUsd === null : !item.eligibleEstimate)),
  ), [findings, filter, storageClass, eligibility]);
  const minimumDurationClasses = useMemo(() => {
    const days: Record<string, number> = { STANDARD_IA: 30, ONEZONE_IA: 30, GLACIER_IR: 90, GLACIER: 90, DEEP_ARCHIVE: 180 };
    return [...new Set(payload.findings.filter(f => f.eligibleEstimate && f.storageClass && days[f.storageClass])
      .map(f => f.storageClass!))].sort().map(name => ({ name, days: days[name] }));
  }, [payload.findings]);
  const [selectedEdge, selectEdge] = useState<Edge>();
  const [finding, selectFinding] = useState<Finding>();
  const findingEdges = finding ? payload.lineage.filter(edge => edge.path === finding.path) : [];
  const rowCount = tab === "findings" ? filteredFindings.length :
    payload[tab].filter(row => row.path.toLowerCase().includes(filter.toLowerCase())).length;
  const chain: Edge[] = [];
  if (selectedEdge) {
    let node: Edge | undefined = selectedEdge;
    for (let hop = 0; node && hop < 8; hop++) {
      chain.unshift(node);
      const via: string = node.via;
      const snapshot: string = node.snapshot;
      const root: string = node.metadata;
      node = payload.lineage.find(edge => edge.path === via && edge.metadata === root &&
        (edge.snapshot === snapshot || edge.kind === "table-metadata"));
    }
  }
  const verdictClass = payload.verdict === "Verified Purged" ? "success" :
    payload.verdict === "Retained / Leaked" ? "attention" : "muted";
  const lifecycleContext = payload.lifecycleContext;
  const lifecycleContextIncomplete = !!lifecycleContext &&
    (lifecycleContext.lifecycle.status === "unavailable" ||
      lifecycleContext.inventoryCoverage !== "complete" || !lifecycleContext.observationsStable);
  const limitedCoverage = !!payload.coverageIssues.length || !!payload.options?.lifecycle_pending ||
    lifecycleContextIncomplete;
  return <div className="report-view">
    <div className="metric-row">
      <Metric label="Recoverable storage" value={number.format(Number(payload.summary.wastedGb)) + " GB"} note={number.format(payload.summary.wastedBytes) + " eligible bytes"}/>
      <Metric label="Monthly storage cost" value={payload.summary.unpricedBytes > 0 && payload.summary.unpricedBytes >= payload.summary.wastedBytes ? "Unavailable" : usd.format(Number(payload.summary.monthlyUsd))} note={payload.summary.unpricedBytes ? "Candidate storage rates missing" : "Based on configured storage rates"}/>
      <Metric label="Evidence coverage" value={limitedCoverage ? "Limited" : "Observed"} note={number.format(payload.summary.versions) + " object versions inspected"}/>
    </div>
    <div className="report-header">
      <span className={"verdict " + verdictClass}><ShieldCheck size={16}/>{payload.verdict}</span>
      <div className="export-actions" aria-label="Report exports">
        <Download size={15}/>{(["json", "html", "pdf", "csv"] as const).map(format => <a key={format} href={exportBase + "/" + format}
          onClick={() => trackAnalyticsEvent("report_export", { format })}>{format.toUpperCase()}</a>)}
      </div>
    </div>
    <p className="inline-note">
      <a href={exportBase + "/triage-csv"} download="bergscope-review-queue.csv">
        <Download size={14}/> Download prioritized review queue
      </a>
      {" · "}Ranks priced candidates, unpriced candidates and excluded findings for human review.
      Confirm ownership and retention before any cleanup.
    </p>
    <p className="inline-note">
      <a href={exportBase + "/lineage-csv"} download="bergscope-lineage.csv">
        <Download size={14}/> Download captured lineage
      </a>
      {" · "}Includes table, snapshot and source references with the report fingerprint.
    </p>
    {limitedCoverage && <section className="inline-note" aria-label="Coverage limitations"><strong>Evidence needs review</strong>
      {payload.options?.lifecycle_pending && <p>Lifecycle processing was marked pending at capture. Check the provider’s processing state and repeat the capture before treating candidates as recoverable.</p>}
      {!!payload.coverageIssues.length && <ul>{payload.coverageIssues.map((item) => <li key={item}><strong>{item}</strong>
        <small>{coverageNextStep(item)}</small></li>)}</ul>}
      <p>Confirm the declared catalog owners, read permissions, and lifecycle state before relying on absence or recovery estimates. Capture again after resolving the gaps.</p>
      <a href="/docs#coverage">Read the evidence guidance <ArrowRight size={14}/></a>
    </section>}
    {lifecycleContext ? <details className="inline-note" aria-label="Storage lifecycle context">
      <summary>Storage lifecycle context · {lifecycleContext.lifecycle.status.replaceAll("_", " ")}</summary>
      <p>{lifecycleContext.provider} settings observed {new Date(lifecycleContext.observedAt).toLocaleString()}.
        {" "}Inventory captured {new Date(lifecycleContext.inventoryCapturedAt).toLocaleString()} and is
        {" "}{lifecycleContext.inventoryCoverage}{lifecycleContext.observationsStable ? " and stable" : " and not confirmed stable"}.</p>
      <p>Versioning: {lifecycleContext.versioning} · Object Lock: {lifecycleContext.objectLock} · Enabled lifecycle rules:
        {" "}{lifecycleContext.lifecycle.enabledRules ?? "not available"} · Overlapping rules:
        {" "}{lifecycleContext.lifecycle.overlappingRules ?? "not available"}</p>
      {lifecycleContext.lifecycle.schedules.length > 0 && <ul>
        {lifecycleContext.lifecycle.schedules.map((item, index) => <li key={item.action + "-" + index}>
          {item.action.replaceAll("_", " ")} · {item.scope} · {JSON.stringify(item.schedule)}
        </li>)}
      </ul>}
      {lifecycleContext.lifecycle.sample && <p>Age-threshold overlap in a deterministic sample of
        {" "}{lifecycleContext.lifecycle.sample.sampledObjects} objects and {lifecycleContext.lifecycle.sample.sampledVersions} versions:
        {" "}{lifecycleContext.lifecycle.sample.pastConfiguredAge} current versions overlap a sampled configured age threshold.
        {lifecycleContext.lifecycle.sample.sampleTruncated && " The sample reached its size limit."}</p>}
      <ul>{lifecycleContext.limitations.map((item, index) => <li key={index}>{item}</li>)}</ul>
    </details> : payload.source.startsWith("Offline") && <p className="inline-note">
      <strong>Storage lifecycle context not recorded.</strong> Offline bundles do not include bucket lifecycle,
      versioning, or Object Lock configuration. Verify those settings separately before interpreting retention or cleanup.
    </p>}
    {payload.summary.unpricedBytes > 0 && <p className="inline-note">{number.format(payload.summary.unpricedBytes)} eligible bytes are missing a storage-class rate.</p>}
    {!!minimumDurationClasses.length && <details className="inline-note">
      <summary>Minimum storage duration charges may apply</summary>
      <p>These minimum durations apply to AWS S3. Other providers may differ. The capture does not establish time spent in each class. Early deletion charges can reduce net savings.</p>
      <ul>{minimumDurationClasses.map(item => <li key={item.name}>{item.name} · {item.days} days</li>)}</ul>
      <a href="https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html" target="_blank" rel="noreferrer">AWS storage class guidance</a>
    </details>}
    {!!payload.danglingReferences?.length && <details className="inline-note">
      <summary>Referenced objects missing from the current inventory ({number.format(payload.danglingReferences.length)})</summary>
      <p>These metadata references have no observed current object version. Check the inventory scope and source permissions before drawing conclusions.</p>
      <ul>{payload.danglingReferences.slice(0, 100).map(path => <li key={path} className="wrap"><code>{path}</code></li>)}</ul>
      {payload.danglingReferences.length > 100 && <p>Showing the first 100. Download JSON for the complete list.</p>}
    </details>}
    <div className="table-head">
      <div className="segmented" aria-label="Report view">
        {([["findings", "Findings"], ["lineage", "Lineage"], ["proof", "Deletion proof"]] as const).map(([key, label]) =>
          <button type="button" key={key} aria-pressed={tab === key} onClick={() => { setTab(key); setVisible(20); selectFinding(undefined); selectEdge(undefined); }}>
            {tab === key && <motion.span className="segment-indicator" layoutId="report-tab-indicator" transition={{ duration: reduceMotion ? 0 : .2, ease: [.2, .75, .25, 1] }} aria-hidden="true"/>}
            <span>{label}</span>
          </button>)}
      </div>
      <input type="search" aria-label="Filter by object path" placeholder="Filter by object path" value={filter} onChange={(event) => { setFilter(event.target.value); setVisible(20); }}/>
    </div>
    {tab === "findings" && <div className="inline-actions">
      <button type="button" className="button outline-button compact" aria-pressed={priority}
        onClick={() => { setPriority(!priority); setVisible(20); }}>
        {priority ? "Show original order" : "Prioritize review"}
      </button>
      {priority && <small>Priced candidates first, then unpriced candidates and excluded findings. Confirm ownership and retention before cleanup.</small>}
      <label>Estimate status<select value={eligibility} onChange={event => {
        setEligibility(event.target.value); setVisible(20); selectFinding(undefined);
      }}><option value="all">All findings</option><option value="eligible">Eligible estimates</option>
        <option value="priced">Priced candidates</option><option value="unpriced">Unpriced candidates</option>
        <option value="excluded">Excluded</option></select></label>
      <label>Storage class<select value={storageClass} onChange={event => {
        setStorageClass(event.target.value); setVisible(20); selectFinding(undefined);
      }}><option value="all">All classes</option>{storageClasses.map(name => <option key={name}>{name}</option>)}</select></label>
      {(eligibility !== "all" || storageClass !== "all" || !!filter) && <button type="button"
        className="button plain compact" onClick={() => { setEligibility("all"); setStorageClass("all"); setFilter(""); setVisible(20); selectFinding(undefined); }}>Clear filters</button>}
      <small role="status">{number.format(filteredFindings.length)} of {number.format(payload.findings.length)} findings</small>
    </div>}
    <motion.div key={tab} className="report-content" initial={{ opacity: 0, y: reduceMotion ? 0 : 4 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: reduceMotion ? .06 : .16, ease: "easeOut" }}>
    {tab === "findings" && finding && <section className="finding-detail" aria-label="Finding details">
      <div className="table-head"><strong>Object finding</strong><button type="button" className="button plain compact" onClick={() => selectFinding(undefined)}>Close details</button></div>
      <p className="wrap"><code>{finding.path}</code></p>
      <dl>
        <div><dt>Version ID</dt><dd className="wrap">{finding.version}</dd></div>
        <div><dt>Storage class</dt><dd>{finding.storageClass ?? "Not recorded"}</dd></div>
        <div><dt>Observed size</dt><dd>{number.format(finding.bytes)} bytes</dd></div>
        <div><dt>Billable size</dt><dd>{finding.billableBytes === undefined ? "Not recorded" : number.format(finding.billableBytes) + " bytes"}</dd></div>
        <div><dt>Recovery estimate</dt><dd>{finding.eligibleEstimate ? "Eligible within captured scope" : "Excluded"}</dd></div>
        <div><dt>Monthly estimate</dt><dd>{!finding.eligibleEstimate ? "Excluded" : finding.monthlyUsd === null ? "Rate unavailable" : usd.format(Number(finding.monthlyUsd))}</dd></div>
      </dl>
      {!!finding.eligibilityReasons?.length && <div><strong>Why this estimate is excluded</strong>
        <ul>{finding.eligibilityReasons.map(reason => <li key={reason}>{reason}</li>)}</ul></div>}
      <p>{findingEdges.length ? "This path has references in the captured metadata. Retained versions may be needed for recovery." : "No references to this path were found in the captured metadata. Eligibility depends on coverage and age requirements."} Estimates do not authorize deletion.</p>
      {!!findingEdges.length && <p><a href={exportBase + "/lineage-csv?" + new URLSearchParams({ path: finding.path }).toString()} download="bergscope-object-lineage.csv">
        <Download size={14}/> Download references for this object
      </a></p>}
      {!!findingEdges.length && <button type="button" className="button plain compact" onClick={() => { selectEdge(findingEdges[0]); setFilter(finding.path); setTab("lineage"); setVisible(20); }}>Inspect linked lineage <ArrowRight size={14}/></button>}
    </section>}
    {tab === "lineage" && !!chain.length && <div className="lineage-chain" aria-label="Selected object lineage">
      {chain.map((node, index) => <div key={node.path + index}>
        {index > 0 && <ArrowRight size={14} aria-hidden="true"/>}
        <span title={node.path}><small>{node.kind.replaceAll("-", " ")}</small>{leaf(node.path)}</span>
      </div>)}
    </div>}
    {rowCount ? <div className="report-table" tabIndex={0} aria-label={tab + " report"}>
      {tab === "lineage" ? <div className="lineage-list">{payload.lineage.filter((edge) => edge.path.toLowerCase().includes(filter.toLowerCase())).slice(0, visible).map((edge, index) =>
        <button type="button" className="lineage-row" aria-pressed={selectedEdge === edge} onClick={() => selectEdge(edge)} key={edge.path + edge.snapshot + edge.via + index}>
          <span><GitBranch size={15}/> {edge.table} / {edge.snapshot}</span><ArrowRight size={14}/><span title={edge.via}>{leaf(edge.via) || "Metadata root"}</span><ArrowRight size={14}/><strong title={edge.path}>{leaf(edge.path)}</strong>
        </button>)}</div> : <table>
        <thead>{tab === "findings" ? <tr><th>Object</th><th>Version</th><th>Finding</th><th>Storage</th></tr> : <tr><th>Target</th><th>Status</th><th>Observation</th></tr>}</thead>
        <tbody>{tab === "findings" ? filteredFindings.slice(0, visible).map((item) =>
          <tr key={item.path + item.version}><td title={item.path}><button type="button" className="finding-link" aria-pressed={finding === item} onClick={() => selectFinding(item)}>{leaf(item.path)}</button></td><td title={item.version}>{item.latest ? "Current" : "Noncurrent"}</td>
            <td>{item.category.replaceAll("-", " ")}{priority && <small>{["Priced candidate", "Unpriced candidate", "Excluded"][reviewPriority(item)]}</small>}</td><td>{item.bytes < 1e6 ? number.format(item.bytes) + " B" : number.format(item.bytes / 1e9) + " GB"}</td></tr>) :
          payload.proof.filter((item) => item.path.toLowerCase().includes(filter.toLowerCase())).slice(0, visible).map((item) =>
            <tr key={item.path}><td title={item.path}>{leaf(item.path)}</td><td>{item.status}</td><td>{item.reason}</td></tr>)}</tbody>
      </table>}
    </div> : <div className="empty-table">{filter ? "No objects match that path." : "No records in this view."}</div>}
    {rowCount > visible && <button className="button plain compact" onClick={() => setVisible(visible + 30)}>Show more <ChevronDown size={16}/></button>}
    </motion.div>
    <div className="fingerprint"><FileCode2 size={15}/><span>SHA-256</span><code>{report.fingerprint}</code></div>
  </div>;
}

export function SandboxTrigger() {
  return <a className="button solid" href="#sandbox" onClick={() => window.dispatchEvent(new Event("bergscope-sandbox-run"))}>
    Run the sandbox
  </a>;
}

export function Sandbox({ initial = "polaris", listenForTrigger = false, autoRun = false }: { initial?: Scenario; listenForTrigger?: boolean; autoRun?: boolean }) {
  const [scenario, setScenario] = useState<Scenario>(initial);
  const [report, setReport] = useState<Report>();
  const [busy, setBusy] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState("");
  const inFlight = useRef(false);

  const scan = useCallback(async () => {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError("");
    const start = performance.now();
    try {
      const next = await api<Report>("demo/" + scenario);
      setReport(next);
      const durationMs = Math.round(performance.now() - start);
      setElapsed(durationMs);
      trackAnalyticsEvent("sandbox_scan_completed", { scenario, duration_ms: durationMs, findings_count: next.payload.findings.length });
    } catch (error) {
      setError(error instanceof Error ? error.message : "Scan failed.");
    } finally {
      setBusy(false);
      inFlight.current = false;
    }
  }, [scenario]);

  useEffect(() => {
    if (!listenForTrigger) return;
    const event = () => { void scan(); };
    window.addEventListener("bergscope-sandbox-run", event);
    if (window.location.hash === "#sandbox" && window.sessionStorage.getItem("bergscope-run-sandbox") === "1") {
      window.sessionStorage.removeItem("bergscope-run-sandbox");
      window.setTimeout(event, 0);
    }
    return () => window.removeEventListener("bergscope-sandbox-run", event);
  }, [listenForTrigger, scan]);

  useEffect(() => {
    if (!autoRun) return;
    const timeout = window.setTimeout(() => void scan(), 0);
    return () => window.clearTimeout(timeout);
  }, [autoRun, scan]);

  return <div className="sandbox">
    <div className="sandbox-sidebar">
      <div className="sandbox-label"><Box size={16}/> Scenario</div>
      {scenarios.map((item) => <button type="button" className="scenario" aria-pressed={scenario === item.id} key={item.id}
        disabled={busy} onClick={() => { setScenario(item.id); setReport(undefined); setError(""); }}>
        <span className="scenario-number">{item.id === "clean" ? <ShieldCheck size={13}/> : item.id === "versioning" ? <GitBranch size={13}/> : <Box size={13}/>}</span>
        <span><strong>{item.title}</strong><small>{item.description}</small></span>
      </button>)}
      <a className="bundle-link" href={"/api/demo/" + scenario + "/bundle"}><Download size={14}/> Download fixture</a>
    </div>
    <div className="sandbox-main">
      <div className="lab-toolbar">
        <div><span className="status-dot"/><strong>Lakehouse Inspector</strong><small>Synthetic scope</small></div>
        <button type="button" className="button solid compact" disabled={busy} onClick={scan}><Play size={15}/>{busy ? "Scanning…" : "Run scan"}</button>
      </div>
      <div aria-live="polite">
        {error && <p role="alert" className="errors">{error}</p>}
        {report ? <><div className="run-note">Scan completed in {(elapsed / 1000).toFixed(2)} s</div>
          <ReportView key={report.fingerprint} report={report} exportBase={"/api/demo/" + scenario + "/export"}/></>
          : <div className="sandbox-ready">
            <div className="ready-icon"><GitBranch size={29}/></div><h3>{busy ? "Reconciling object versions" : "Ready to inspect"}</h3>
            <p>Parse real Avro manifests and compare their file references with a simulated bucket inventory.</p>
            <div><span>metadata.json</span><ArrowRight size={13}/><span>Avro manifests</span><ArrowRight size={13}/><span>Object versions</span></div>
          </div>}
      </div>
    </div>
  </div>;
}
