"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { Dashboard, type DashboardRun, type DashboardSummary, type PageId } from "./dashboard";
import Link from "next/link";
import { ArrowRight, Cloud, Download, Github, LogOut, ShieldCheck, Trash2, Upload } from "lucide-react";
import { api, ApiError, jsonPost, Report } from "@/lib/report";
import { campaignSource, trackAnalyticsEvent } from "@/lib/analytics";
import { ReportView } from "./sandbox";
import { RunFeedback } from "./run-feedback";
import { SharedFeedback } from "./shared-feedback";

type Membership = { id: string; name: string; role: "owner" | "admin" | "member" };
type Person = { email: string; workspaces: Membership[] };
type Run = DashboardRun & { id: string; status: string; kind: string; created_at: string; error?: string;
  retry_count?: number; retry_after?: string | null };
type RunResult = { status: string; report: Report | null; error?: string };
type PendingInvitation = { recipient: string; role: string; expires_at: string };
const workspacePages: PageId[] = ["overview", "runs", "monitor", "alerts", "reports", "keys", "team", "billing", "settings"];

function sessionUnavailableMessage(error: unknown) {
  if (error instanceof ApiError && error.status === 503) return "The workspace service is temporarily unavailable.";
  if (error instanceof ApiError && error.status >= 500) return "Bergscope could not verify your session because a service is unavailable.";
  return "Bergscope could not connect to the workspace service.";
}

function shellQuote(value: string) {
  return "'" + value.replaceAll("'", "'\"'\"'") + "'";
}

function makeLocalSubmit(form: HTMLFormElement, workspaceId: string) {
  const input = new FormData(form);
  const get = (name: string) => String(input.get(name) ?? "").trim();
  const rows = (name: string) => get(name).split(/\r?\n/).map(value => value.trim()).filter(Boolean);
  const connection = get("connection");
  if (connection !== "aws") return { error: "Customer-run CLI submission is available for AWS scopes. Ask your storage administrator about the configured S3-compatible endpoint." };
  const bucket = get("bucket");
  const prefix = get("prefix");
  if (!bucket || !prefix) return { error: "Enter the AWS bucket and literal prefix first." };
  const catalog = get("catalog");
  const namespaces = rows("namespaces");
  const metadata = rows("metadata");
  if (catalog && !namespaces.length) return { error: "Add at least one Glue namespace before building the command." };
  if (!catalog && !metadata.length) return { error: "Add at least one current metadata S3 URI, or enter a Glue catalog and namespace." };

  const args = ["iceberg-ledger submit", "--workspace " + shellQuote(workspaceId),
    "--bucket " + shellQuote(bucket), "--prefix " + shellQuote(prefix),
    "--region " + shellQuote(get("region") || "us-east-1")];
  const profile = get("profile");
  if (profile) args.push("--profile " + shellQuote(profile));
  if (catalog) args.push("--catalog " + shellQuote(catalog));
  for (const namespace of namespaces) args.push("--namespace " + shellQuote(namespace));
  for (const uri of metadata) args.push("--metadata " + shellQuote(uri));
  for (const uri of rows("baseline")) args.push("--baseline " + shellQuote(uri));
  const targets = rows("targets");
  if (targets.length) args.push("--targets ./bergscope-targets.txt");
  const selection = get("selection");
  if (selection) {
    try { JSON.parse(selection); } catch { return { error: "Enter a valid JSON table, partition, or window selector first." }; }
    args.push("--select " + shellQuote(selection));
  }
  if (input.get("ownership") === "on") args.push("--attest-complete");
  if (input.get("emptyScope") === "on") args.push("--no-active-tables");
  const rates: Record<string, string> = { STANDARD: get("rate") || "0.023" };
  const otherRates = get("otherRates");
  if (otherRates) {
    try {
      const parsed: unknown = JSON.parse(otherRates);
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed) ||
        Object.values(parsed).some(rate => (typeof rate !== "number" && typeof rate !== "string") ||
          String(rate).trim() === "" || !Number.isFinite(Number(rate)) || Number(rate) < 0 || Number(rate) > 100)) throw new Error();
      Object.assign(rates, parsed);
    } catch { return { error: "Enter a valid storage-class rates JSON object before building the command." }; }
  }
  const options = JSON.stringify({ rates, rate_unit: get("rateUnit") || "GiB",
    lifecycle_pending: input.get("pending") === "on" }, null, 2);
  const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d{3}Z$/, "Z");
  args.push("--options ./bergscope-analysis-options.json", "--out ./bergscope-report-" + stamp + ".json");
  return { command: args.map((arg, index) => index === 0 ? arg : "  " + arg).join(" \\\n"), options, targets: targets.join("\n") + (targets.length ? "\n" : "") };
}

function recoverySteps(message?: string): string[] {
  if (!message) return ["Review the run status and contact support if the failure persists."];
  const text = message.toLowerCase();
  if (text.includes("monthly scan allowance")) return ["Review your monthly usage and plan in Billing.", "Wait for the allowance to reset or change your plan before submitting another run."];
  if (text.includes("hosted aws identity")) return ["Contact Bergscope support to confirm hosted AWS access.", "Alternatively, use the Inspector CLI to create an offline bundle."];
  if (text.includes("cloud access was denied") || text.includes("credentials were rejected")) return [
    "Verify the role trust policy and scoped read-only permissions.", "Run the connection check before retrying."];
  if (text.includes("resource was not found")) return ["Check the bucket, region, catalog and metadata paths.", "Run the connection check before retrying."];
  if (text.includes("service could not complete")) return ["Check cloud service availability.", "Retry after the service is available."];
  return ["Check the configured scope and bundle format.", "Contact support if the failure persists."];
}

function RunRecovery({ error, navigate, role, runId }: { error?: string; navigate: (page: PageId) => void; role: Membership["role"]; runId?: string }) {
  const text = (error ?? "").toLowerCase();
  const destination = text.includes("monthly scan allowance") ? "billing" :
    text.includes("cloud") || text.includes("credentials") || text.includes("resource") ? "monitor" : "runs";
  return <details><summary>Recovery guidance</summary>
    <ul>{recoverySteps(error).map(step => <li key={step}>{step}</li>)}</ul>
    {(destination !== "billing" || role === "owner") && (destination !== "monitor" || role !== "member") &&
    <button type="button" className="button outline-button compact" onClick={() => navigate(destination)}>
      {destination === "billing" ? "Open billing" : destination === "monitor" ? "Open connection settings" : "Open evidence runs"}
    </button>}{" "}
    <Link href={"/contact?context=evidence-review" + (runId && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(runId) ? "&run=" + runId : "")}>Contact support</Link>
  </details>;
}

type FindingState = { category?: string; eligibleEstimate?: boolean; bytes?: number; billableBytes?: number;
  eligibilityReasons?: string[];
  latest?: boolean; storageClass?: string; monthlyUsd?: string | null };

function findingDescription(state: FindingState | null) {
  if (!state) return "No finding";
  return [state.category, state.bytes == null ? undefined : `${state.bytes.toLocaleString()} bytes`,
    state.billableBytes == null ? undefined : `${state.billableBytes.toLocaleString()} billable bytes`,
    state.latest == null ? undefined : state.latest ? "Current version" : "Noncurrent version",
    state.storageClass, state.eligibleEstimate == null ? undefined : state.eligibleEstimate ? "Eligible estimate" : "Excluded",
    state.monthlyUsd == null ? undefined : `$${state.monthlyUsd}/month`,
    ...(state.eligibilityReasons ?? [])].filter(Boolean).join(" · ");
}
type Comparison = { before: string; after: string; delta: Record<string, number | string>; note: string;
  lineageChanges?: { status: "available" | "unavailable"; total: number; newlyObserved?: number;
    noLongerObserved?: number; unchanged?: number; rows: { table: string; snapshot: string; kind: string;
      via: string; metadata: string; path: string; change: string }[] };
  policyChanges?: { table: string; section: string; name: string; before: unknown; after: unknown;
    beforePresent: boolean; afterPresent: boolean }[];
  storageClassChanges?: { storageClass: string; before: { bytes: number; unpricedBytes: number };
    after: { bytes: number; unpricedBytes: number }; deltaBytes: number }[];
  costComparison?: { status: "comparable" | "partial_pricing" | "unavailable"; beforeUnpricedBytes: number; afterUnpricedBytes: number };
  proofChanges?: { total: number; offset: number; unchanged?: number;
    transitions?: { before: string; after: string; count: number }[]; rows: { path: string;
    before: { status: string; reason: string } | null; after: { status: string; reason: string } | null }[] };
  findingChanges?: { total: number; offset?: number; counts?: Record<string, number>; ordering?: string;
    rows: { path: string; version: string; change: string; before: FindingState | null; after: FindingState | null }[] } };

function CaptureTrend({runs, root}: {runs: Run[]; root: string}) {
  const [rows, setRows] = useState<{from: Run; to: Run; result?: Comparison; error?: string}[]>([]);
  const [busy, setBusy] = useState(false);
  const [loadedKey, setLoadedKey] = useState("");
  const recent = runs.filter(run => run.status === "completed")
    .sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at)).slice(-6);
  const recentKey = recent.map(run => run.id + ":" + (run.fingerprint ?? "")).join("|");
  const loaded = !!loadedKey && loadedKey === recentKey;
  function downloadTrend() {
    const cell = (value: unknown) => {
      const text = value == null ? "" : String(value);
      const safe = typeof value === "string" && (/^\s*[=+@-]/.test(text) || /^[\t\r\n]/.test(text)) ? "'" + text : text;
      return '"' + safe.replaceAll('"', '""') + '"';
    };
    const data: unknown[][] = [["baseline_run", "later_run", "baseline_capture", "later_capture",
      "baseline_fingerprint", "later_fingerprint", "comparison_status", "candidate_bytes_change",
      "findings_change", "estimated_monthly_usd_change", "cost_status", "note"]];
    for (const {from, to, result, error} of rows) {
      data.push([from.id, to.id, from.captured_at ?? from.created_at, to.captured_at ?? to.created_at,
        result?.before, result?.after, result ? "Verified comparison" : "Not comparable",
        result?.delta.wastedBytes, result?.delta.findings, result?.delta.monthlyUsd,
        result?.costComparison?.status, result?.note ?? error]);
    }
    const blob = new Blob([data.map(row => row.map(cell).join(",")).join("\r\n")], {type: "text/csv;charset=utf-8"});
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url; link.download = "bergscope-capture-changes.csv"; link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  async function loadTrend() {
    setBusy(true); setRows([]); setLoadedKey("");
    try {
      const comparisons = [];
      for (let i = 1; i < recent.length; i++) {
        const from = recent[i - 1], to = recent[i];
        try {
          const result = await api<Comparison>(root + "compare?before=" + encodeURIComponent(from.id)
            + "&after=" + encodeURIComponent(to.id) + "&format=summary");
          comparisons.push({from, to, result});
        } catch (err) {
          comparisons.push({from, to, error: err instanceof Error ? err.message : "Comparison unavailable."});
        }
      }
      setRows(comparisons); setLoadedKey(recentKey);
    } finally { setBusy(false); }
  }
  return <section className="surface">
    <h2>Recent capture changes</h2>
    <p>Review changes between adjacent runs in the six most recent completed captures. Each pair must pass signature, scope and coverage checks.</p>
    {recent.length < 2 ? <p>Complete two runs to review changes over time.</p> :
      <button type="button" className="button outline-button compact" disabled={busy} onClick={loadTrend}>
        {busy ? "Checking captures…" : loaded ? "Refresh capture changes" : "Check capture changes"}</button>}
    {loaded && <div className="capture-trend" aria-live="polite">
      <button type="button" className="button outline-button compact" onClick={downloadTrend}>
        <Download size={15}/> Download capture changes CSV</button>
      {rows.map(({from, to, result, error}) => <article key={from.id + to.id}>
        <strong>{new Date(from.captured_at ?? from.created_at).toLocaleString()} → {new Date(to.captured_at ?? to.created_at).toLocaleString()}</strong>
        {result ? <><p>Candidate bytes change: {Number(result.delta.wastedBytes ?? 0).toLocaleString()} · Findings change: {Number(result.delta.findings ?? 0).toLocaleString()}
          {result.costComparison?.status === "comparable" && result.delta.monthlyUsd != null
            ? ` · Estimated monthly USD change: ${result.delta.monthlyUsd}` : " · Cost change unavailable"}</p>
          <small>Verified comparison · {result.before.slice(0, 10)} → {result.after.slice(0, 10)}. Observations do not prove deletion or savings.</small></>
          : <p>Not comparable. {error}</p>}
      </article>)}
    </div>}
  </section>;
}

function CompareEvidence({runs, root}: {runs: Run[]; root: string}) {
  const completed = runs.filter(run => run.status === "completed");
  const [selectedRuns, setSelectedRuns] = useState<Record<string, Run>>({});
  const [before, setBefore] = useState("");
  const [after, setAfter] = useState("");
  const [result, setResult] = useState<Comparison | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const captureTime = (run: Run) => Date.parse(run.captured_at ?? run.created_at);
  async function moreLineageChanges() {
    if (!result?.lineageChanges || busy) return;
    setBusy(true); setError("");
    try {
      const next = await api<Comparison>(root + "compare?before=" + encodeURIComponent(before)
        + "&after=" + encodeURIComponent(after) + "&offset=" + result.lineageChanges.rows.length);
      if (!next.lineageChanges || next.before !== result.before || next.after !== result.after) {
        throw new Error("Comparison changed. Run the comparison again.");
      }
      const page = next.lineageChanges;
      setResult(previous => previous?.lineageChanges ? { ...previous, lineageChanges: {
        ...previous.lineageChanges, rows: [...previous.lineageChanges.rows, ...page.rows],
      }} : previous);
    } catch (err) { setError(err instanceof Error ? err.message : "Additional lineage changes unavailable."); }
    finally { setBusy(false); }
  }
  async function moreChanges() {
    if (!result?.findingChanges || busy) return;
    setBusy(true); setError("");
    try {
      const offset = result.findingChanges.rows.length;
      const next = await api<Comparison>(root + "compare?before=" + encodeURIComponent(before) +
        "&after=" + encodeURIComponent(after) + "&offset=" + offset);
      if (!next.findingChanges || next.before !== result.before || next.after !== result.after) {
        throw new Error("Comparison changed. Run the comparison again.");
      }
      const page = next.findingChanges;
      setResult(previous => previous?.findingChanges ? { ...previous, findingChanges: {
        ...previous.findingChanges, rows: [...previous.findingChanges.rows, ...page.rows],
      }} : previous);
    } catch (err) { setError(err instanceof Error ? err.message : "Additional changes unavailable."); }
    finally { setBusy(false); }
  }
  async function moreProofChanges() {
    if (!result?.proofChanges || busy) return;
    setBusy(true); setError("");
    try {
      const next = await api<Comparison>(root + "compare?before=" + encodeURIComponent(before)
        + "&after=" + encodeURIComponent(after) + "&offset=" + result.proofChanges.rows.length);
      if (!next.proofChanges || next.before !== result.before || next.after !== result.after) {
        throw new Error("Comparison changed. Run the comparison again.");
      }
      const page = next.proofChanges;
      setResult(previous => previous?.proofChanges ? { ...previous, proofChanges: {
        ...previous.proofChanges, rows: [...previous.proofChanges.rows, ...page.rows],
      }} : previous);
    } catch (err) { setError(err instanceof Error ? err.message : "Additional proof changes unavailable."); }
    finally { setBusy(false); }
  }
  async function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setResult(null); setError("");
    try {
      setResult(await api<Comparison>(root + "compare?before=" + encodeURIComponent(before) + "&after=" + encodeURIComponent(after)));
    } catch (err) { setError(err instanceof Error ? err.message : "Comparison unavailable."); }
    finally { setBusy(false); }
  }
  const choices = [...completed, ...Object.values(selectedRuns).filter(run => !completed.some(item => item.id === run.id))];
  const baseline = choices.find(run => run.id === before);
  const later = choices.find(run => run.id === after);
  const ordered = !baseline || !later || (captureTime(baseline) < captureTime(later) &&
    Date.parse(baseline.created_at) <= Date.parse(later.created_at));
  const differentScope = !!baseline && !!later && !!baseline.scope && !!later.scope &&
    (baseline.scope.bucket !== later.scope.bucket || baseline.scope.prefix !== later.scope.prefix);
  const differentSource = !!baseline?.source && !!later?.source &&
    (baseline.source === "Synthetic sandbox") !== (later.source === "Synthetic sandbox");
  const options = (side: "before" | "after") => choices.map(run => <option key={run.id} value={run.id}
    disabled={side === "before" ? !!later && (captureTime(run) >= captureTime(later) ||
      Date.parse(run.created_at) > Date.parse(later.created_at)) : !!baseline &&
      (captureTime(run) <= captureTime(baseline) || Date.parse(run.created_at) < Date.parse(baseline.created_at))}>
    {new Date(run.captured_at ?? run.created_at).toLocaleString()} · {run.id.slice(0, 8)}
    {run.source === "Synthetic sandbox" ? " · Practice" : ""}
    {run.scope ? ` · ${run.scope.bucket}/${run.scope.prefix}` : ""}
  </option>);
  return <><section className="surface">
    <h2>Compare signed evidence</h2>
    <p>Compare two completed runs with matching scope, table identities and analysis settings. Changes describe observations and do not establish deletion or savings.</p>
    {choices.length < 2 ? <p>Complete two comparable evidence runs to enable comparison. Browse older runs below to find additional candidates.</p> :
      <form className="form-stack" onSubmit={compare}>
        <label>Baseline run<select required disabled={busy} value={before} onChange={e => {
          const id = e.target.value; const run = choices.find(item => item.id === id);
          if (run) setSelectedRuns(previous => ({ ...previous, [id]: run }));
          setBefore(id); setResult(null); setError("");
        }}>
          <option value="">Select baseline</option>{options("before")}</select></label>
        <label>Later run<select required disabled={busy} value={after} onChange={e => {
          const id = e.target.value; const run = choices.find(item => item.id === id);
          if (run) setSelectedRuns(previous => ({ ...previous, [id]: run }));
          setAfter(id); setResult(null); setError("");
        }}>
          <option value="">Select later run</option>{options("after")}</select></label>
        {!ordered && <p role="status">Choose a later capture created after the baseline run.</p>}
        {(differentScope || differentSource) && <p role="status">Choose two captures from the same storage scope and evidence type. Practice data cannot be compared with customer evidence.</p>}
        <button className="button outline-button compact" disabled={busy || !before || !after || before === after || !ordered || differentScope || differentSource}>
          {busy ? "Comparing…" : "Compare runs"}</button>
      </form>}
    {error && <p className="errors" role="alert">{error}</p>}
    {result && <div role="status"><p>Signatures and comparison scope verified.</p>
      <dl className="comparison-fingerprints">
        <div><dt>Baseline SHA-256</dt><dd><code>{result.before}</code></dd></div>
        <div><dt>Later SHA-256</dt><dd><code>{result.after}</code></dd></div>
      </dl>
      <a className="button outline-button compact" href={"/api/" + root + "compare?before=" + encodeURIComponent(before)
        + "&after=" + encodeURIComponent(after) + "&format=csv"} download="bergscope-comparison.csv">
        <Download size={15}/> Download comparison CSV
      </a>
      <small>Includes all changed findings and both source fingerprints. The CSV is derived from signed reports.</small>
      <ul>{Object.entries(result.delta).map(([key, delta]) => <li key={key}>{({
        wastedBytes: "Candidate bytes", objects: "Objects", versions: "Versions",
        findings: "Findings", monthlyUsd: "Estimated monthly USD"
      } as Record<string,string>)[key] ?? key} change: {delta}</li>)}</ul>
      {result.costComparison?.status === "partial_pricing" && <p className="inline-note">
        Cost change unavailable because candidate storage is partly unpriced. Baseline: {result.costComparison.beforeUnpricedBytes.toLocaleString()} bytes unpriced.
        {" "}Later: {result.costComparison.afterUnpricedBytes.toLocaleString()} bytes unpriced.
      </p>}
      {result.costComparison?.status === "unavailable" && <p className="inline-note">Cost change unavailable for these reports.</p>}
      <p>{result.note}</p>
      {result.policyChanges && <details>
        <summary>Retention policy changes ({result.policyChanges.length.toLocaleString()})</summary>
        <p>These are observed table properties and reference retention settings. Policy changes do not establish that files were removed.</p>
        {!!result.policyChanges.length && <a className="button outline-button compact" href={"/api/" + root + "compare?before=" + encodeURIComponent(before)
          + "&after=" + encodeURIComponent(after) + "&format=policy-csv"} download="bergscope-policy-changes.csv">
          <Download size={15}/> Download policy changes CSV
        </a>}
        {result.policyChanges.length ? <ul>{result.policyChanges.map(row =>
          <li key={row.table + row.section + row.name}><strong>{row.table} · {row.name}</strong>
            <small>{row.section}: {row.beforePresent ? JSON.stringify(row.before) : "Not set"} → {row.afterPresent ? JSON.stringify(row.after) : "Not set"}</small>
          </li>)}</ul> : <p>No changes in recorded settings.</p>}
      </details>}
      {!!result.storageClassChanges?.length && <details>
        <summary>Candidate storage by class</summary>
        <p>Eligible observed bytes by storage class. Changes do not establish realized savings.</p>
        <a className="button outline-button compact" href={"/api/" + root + "compare?before=" + encodeURIComponent(before)
          + "&after=" + encodeURIComponent(after) + "&format=class-csv"} download="bergscope-storage-classes.csv">
          <Download size={15}/> Download storage class CSV
        </a>
        <ul>{result.storageClassChanges.map(row => <li key={row.storageClass}>
          <strong>{row.storageClass}</strong> · {row.before.bytes.toLocaleString()} → {row.after.bytes.toLocaleString()} bytes
          {" "}({row.deltaBytes > 0 ? "+" : ""}{row.deltaBytes.toLocaleString()})
          {(row.before.unpricedBytes > 0 || row.after.unpricedBytes > 0) &&
            <small>Unpriced bytes: {row.before.unpricedBytes.toLocaleString()} → {row.after.unpricedBytes.toLocaleString()}</small>}
        </li>)}</ul>
      </details>}
      {result.lineageChanges && <details>
        <summary>Observed lineage changes ({result.lineageChanges.total.toLocaleString()})</summary>
        {result.lineageChanges.status === "unavailable" ? <p>Lineage was not recorded in both captures.</p> : <>
          <p>{result.lineageChanges.newlyObserved?.toLocaleString()} newly observed · {result.lineageChanges.noLongerObserved?.toLocaleString()} no longer observed · {result.lineageChanges.unchanged?.toLocaleString()} unchanged edges.</p>
          <p>Changes describe recorded references. An absent reference does not prove physical deletion.</p>
          {!!result.lineageChanges.total && <a className="button outline-button compact"
            href={"/api/" + root + "compare?before=" + encodeURIComponent(before) + "&after=" + encodeURIComponent(after)
              + "&format=lineage-csv"} download="bergscope-lineage-changes.csv">
            <Download size={15}/> Download lineage changes CSV</a>}
          {result.lineageChanges.rows.map(row => <article className="run-row" key={JSON.stringify(row)}>
            <span className="wrap"><strong>{row.path}</strong><small>{row.change} · {row.table} · {row.kind}</small>
              <small>Snapshot {row.snapshot} · via {row.via} · {row.metadata}</small></span>
          </article>)}
          {result.lineageChanges.total > result.lineageChanges.rows.length && <button type="button"
            className="button outline-button compact" disabled={busy} onClick={() => void moreLineageChanges()}>
            {busy ? "Loading…" : "Load more lineage changes"}</button>}
        </>}
      </details>}
      {result.proofChanges && <details>
        <summary>Deletion target changes ({result.proofChanges.total.toLocaleString()})</summary>
        <p>Compare bounded verdicts for requested targets. A missing target was not requested in that capture.</p>
        {result.proofChanges.unchanged !== undefined && <p>{result.proofChanges.unchanged.toLocaleString()} unchanged targets.</p>}
        {!!result.proofChanges.transitions?.length && <ul aria-label="Verdict transitions">
          {result.proofChanges.transitions.map(item => <li key={item.before + item.after}>
            {item.before} → {item.after} · {item.count.toLocaleString()}
          </li>)}
        </ul>}
        <a className="button outline-button compact" download="bergscope-proof-comparison.csv"
          href={"/api/" + root + "compare?before=" + encodeURIComponent(before) + "&after=" + encodeURIComponent(after) + "&format=proof-csv"}>
          <Download size={15}/> Download target changes CSV</a>
        {result.proofChanges.rows.map(row => <article className="run-row" key={row.path}>
          <span className="wrap"><strong>{row.path}</strong>
            <small>Before: {row.before ? `${row.before.status} · ${row.before.reason}` : "Not requested"}</small>
            <small>After: {row.after ? `${row.after.status} · ${row.after.reason}` : "Not requested"}</small></span>
        </article>)}
        {result.proofChanges.total > result.proofChanges.rows.length && <button type="button"
          className="button outline-button compact" disabled={busy} onClick={() => void moreProofChanges()}>
          {busy ? "Loading…" : "Load more target changes"}</button>}
      </details>}
      {result.findingChanges && <details>
        <summary>Object-level changes ({result.findingChanges.total.toLocaleString()})</summary>
        {result.findingChanges.counts && <p>{Object.entries(result.findingChanges.counts)
          .map(([label, count]) => `${label}: ${count.toLocaleString()}`).join(" · ")}</p>}
        {result.findingChanges.ordering && <small>{result.findingChanges.ordering}. No longer reported does not establish deletion.</small>}
        <p>Changes reflect finding membership and attributes. A finding no longer reported does not establish deletion.</p>
        {result.findingChanges.rows.map(row => <article className="run-row" key={row.path + row.version}>
          <span className="wrap"><strong>{row.change}</strong><small>{row.path} · {row.version}</small>
            <small>Before: {findingDescription(row.before)}</small>
            <small>After: {findingDescription(row.after)}</small>
          </span>
        </article>)}
        {result.findingChanges.total > result.findingChanges.rows.length && <>
          <p>Showing {result.findingChanges.rows.length} of {result.findingChanges.total} changes.</p>
          <button type="button" className="button outline-button compact" disabled={busy} onClick={() => void moreChanges()}>
            {busy ? "Loading…" : "Load more changes"}</button>
        </>}
      </details>}
    </div>}
  </section><CaptureTrend runs={runs} root={root}/></>;
}
type ReviewEvent = { id: string; event_type: string; note: string; report_fingerprint: string;
  created_at: string; actor_email: string | null; assigned_to_email: string | null };
type ReviewBundle = { case: { id: string; status: "pending" | "approved" | "rejected" | "more_evidence";
  report_fingerprint: string; assigned_to: string | null; assigned_to_email: string | null;
  opened_by_email: string | null; updated_at: string } | null;
  events: ReviewEvent[]; can_assign: boolean; can_decide: boolean };
type ReviewQueueItem = { id: string; run_id: string; status: string; report_fingerprint: string;
  assigned_to_email: string | null; updated_at: string };
type Notice = { run_id: string; kind: string; detail: Record<string, unknown>; created_at: string;
  acknowledged_at: string | null; acknowledged_by: string | null; acknowledged_by_email: string | null };
type AlertIncident = { id: string; monitor_id: string; kind: string; status: "open" | "acknowledged" | "resolved";
  first_seen_at: string; last_seen_at: string; resolved_at: string | null; occurrence_count: number;
  assigned_to: string | null; assigned_to_email: string | null;
  latest_run_id: string; acknowledged_at: string | null; acknowledged_by_email: string | null;
  detail: Record<string, unknown> | null };
type PolicyChange = { table: string; field: string; before: unknown; after: unknown };
function policyChangeDetails(detail: AlertIncident["detail"]): PolicyChange[] {
  if (!Array.isArray(detail?.changes)) return [];
  return detail.changes.filter((item): item is PolicyChange => !!item && typeof item === "object" &&
    typeof item.table === "string" && typeof item.field === "string");
}
function policyValue(value: unknown): string {
  return value == null ? "Not set" : typeof value === "string" ? value : JSON.stringify(value);
}
function incidentEvidence(detail: AlertIncident["detail"], key: string): string[] {
  const value = detail?.[key];
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}
const incidentGuidance: Record<string, string> = {
  scan_failed: "Open the source run for its error. Check the connection and permissions before resuming the monitor.",
  coverage: "Review the coverage gaps in the source report. Resolve missing access or wait for lifecycle processing before relying on estimates.",
  policy_drift: "Compare the recorded table policy changes with your intended retention settings.",
  storage_leak: "Review candidate object versions and their lineage before considering cleanup outside Bergscope.",
  missing_referenced_object: "Check the referenced paths and version inventory with your storage owner before changing objects.",
  deletion_retained: "Review the retained snapshot references and object versions for the requested deletion targets.",
  plan_limit: "Review the workspace’s monthly run allowance and next scheduled attempt before changing the plan.",
};
type NotificationPreference = { email_alerts: boolean; email_configured: boolean };
type AlertDelivery = { id: string; kind: string; status: "pending" | "sending" | "sent" | "failed" | "cancelled";
  attempt_count: number; next_attempt_at: string; sent_at: string | null; last_error: string | null; created_at: string };
type Monitor = { id: string; name: string; schedule_hours: number; enabled: boolean; next_run: string;
  storage_alert_min_bytes: number;
  last_run_status: "queued" | "running" | "completed" | "failed" | null; last_run_at: string | null;
  last_run_error: string | null;
  last_success_at: string | null; last_failure_at: string | null;
  scope_state: "allowed" | "needs_confirmation" | "outside_scope" };
type MonitorFinding = { path: string; version: string; bytes: number; latest: boolean; storageClass: string;
  category: string; eligibleEstimate: boolean; monthlyUsd: string | null };
type MonitorFindingChanges = { status: "detail_limit" } | { status: "unavailable" } | { status: "available";
  introducedCount: number; noLongerFlaggedCount: number; changedCount: number;
  introduced: MonitorFinding[]; noLongerFlagged: MonitorFinding[];
  changed: { before: MonitorFinding; after: MonitorFinding }[] };
type MonitorDelta = { wastedBytes?: number; monthlyUsd?: string; findings?: number;
  objects?: number; versions?: number; reachable?: number; findingChanges?: MonitorFindingChanges };
type MonitorSnapshot = { id: string; status: string; created_at: string; changed_at: string; fingerprint: string;
  summary: { wastedBytes: number; monthlyUsd: string; unpricedBytes?: number; findings: number; reachable: number; objects: number; versions: number };
  coverage_issues: string[]; verdict: string;
  comparison: { status: "baseline" | "not_comparable" } | { status: "comparable"; delta: MonitorDelta } };
type PreflightResult = { ok: boolean; readOnly: boolean; checks: { name: string; status: "pass" | "warning" | "fail"; detail: string }[];
  lifecycleProjection?: { overlappingRules: number; possibleActions: Record<string, number>; limitations: string;
    schedules?: { action: string; schedule: Record<string, string | number | boolean>;
      scope?: "conditional" | "prefix_only"; prefix?: string | null }[]; scheduleCount?: number;
    sample?: { currentVersionsSampled: number; pastConfiguredAge: number; pastConfiguredAgeByAction?: Record<string, number>; listingTruncated: boolean;
      noncurrentVersionsEvaluated?: number; noncurrentPastConfiguredAgeByAction?: Record<string, number>;
      scheduleListTruncated: boolean; limitations: string } } | null };
type TeamMember = { id: string; email: string; role: string };
type Token = { id: string; label: string; created_at: string; expires_at: string | null; last_used_at: string | null; request_count: number; scopes: string[] };
type Billing = { account: { plan: string; status: string; provider: string; past_due_ends_at: string | null } | null; paidAccess: boolean; runLimit: number; usedRuns: number;
  resetsAt?: string;
  checkoutPending?: { provider: string; plan: string; expires_at: string } | null;
  tableLimit: number; monitorLimit: number;
  scope: { bucket: string; prefix: string; bound_at: string } | null;
  profile: { buyer_name: string; country: string; tax_id: string | null } | null;
  providers: string[]; invoicesHaveMore: boolean; invoices: { provider: string; provider_invoice: string; currency: string; minor_amount: number; paid_at: string }[] };
type Analytics = { events: { name: string; count: number }[]; timeToValueSeconds: number | null;
  timeToCompleteSeconds: number | null;
  firstNonSyntheticRunSeconds?: number | null; firstNonSyntheticCompleteSeconds?: number | null;
  retainedRunsBySource?: { kind: string; completed: number; coverage_complete: number }[];
  activity: { day: string; runs: number }[]; retention90Days: { active_days: number; active_weeks: number } };
type RunActivity = { day: string; runs: number };

const value = (form: FormData, key: string) => String(form.get(key) ?? "").trim();
const lines = (form: FormData, key: string) => value(form, key).split(/\r?\n/).filter(Boolean);
const signedMoney = (value: string) => {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "cost change unavailable";
  return `${amount > 0 ? "+" : amount < 0 ? "−" : ""}$${Math.abs(amount).toFixed(2)}/month estimate`;
};

type PlanId = "design_partner" | "platform" | "enterprise";
const planNames: Record<PlanId, string> = { design_partner: "Design Partner", platform: "Platform", enterprise: "Enterprise" };

function PasswordReset({ onClose }: { onClose: () => void }) {
  const [token, setToken] = useState("");
  const [ready, setReady] = useState(false);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [completed, setCompleted] = useState(false);
  useEffect(() => {
    let active = true;
    const value = new URLSearchParams(window.location.hash.slice(1)).get("reset");
    void Promise.resolve().then(() => {
      if (!active) return;
      if (value && /^[A-Za-z0-9_-]{40,100}$/.test(value)) {
        setToken(value);
        window.history.replaceState(null, "", window.location.pathname + window.location.search);
      }
      setReady(true);
    });
    return () => { active = false; };
  }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true); setMessage("");
    try {
      if (token) {
        if (data.get("password") !== data.get("confirm")) throw new Error("Passwords do not match.");
        await api("auth/password-reset/complete", jsonPost({token, password:String(data.get("password"))}));
        setToken("");
        setCompleted(true);
        setMessage("Password updated. Return to sign in.");
      } else {
        await api("auth/password-reset/request", jsonPost({email:value(data,"email")}));
        setMessage("If a password account exists for this email, a reset link will be sent.");
      }
    } catch (error) { setMessage(error instanceof Error ? error.message : "Unable to reset password."); }
    finally { setBusy(false); }
  }
  if (!ready) return <p role="status">Loading…</p>;
  if (completed) return <div className="surface form-stack">
    <p className="inline-note" role="status">{message}</p>
    <button className="button solid" type="button" onClick={onClose}>Return to sign in</button>
  </div>;
  return <form className="surface form-stack" onSubmit={submit}>
    <h2>{token ? "Choose a new password" : "Reset your password"}</h2>
    {token ? <><p>Resetting your password signs out existing sessions.</p>
      <label>New password<input name="password" type="password" minLength={12} maxLength={128} autoComplete="new-password" required/></label>
      <label>Confirm password<input name="confirm" type="password" minLength={12} maxLength={128} autoComplete="new-password" required/></label>
    </> : <label>Email<input name="email" type="email" autoComplete="email" required/></label>}
    <button className="button solid" disabled={busy}>{token ? "Update password" : "Send reset link"}</button>
    <button className="button plain compact" type="button" onClick={onClose}>Back to sign in</button>
    {message && <p className="inline-note" role="status">{message}</p>}
  </form>;
}

function Login({ reload, initialSignup = false, initialPlan }: { reload: () => Promise<void>; initialSignup?: boolean; initialPlan?: PlanId }) {
  const [signup, setSignup] = useState(initialSignup);
  const [github, setGithub] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [reset, setReset] = useState(false);
  useEffect(() => {
    void Promise.resolve().then(() => {
      if (new URLSearchParams(window.location.hash.slice(1)).has("reset")) setReset(true);
    });
  }, []);
  useEffect(() => { void api<{ github: boolean }>("auth/providers").then(result => setGithub(result.github)).catch(() => {}); }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const credentials = { email: value(data, "email"), password: String(data.get("password") ?? "") };
      await api("auth/" + (signup ? "signup" : "login"), jsonPost(signup ?
        { ...credentials, workspace: value(data, "workspace"), website: value(data, "website"), legal_acceptance: data.get("legal_acceptance") === "on", campaign_source: campaignSource() } : credentials));
      if (signup) trackAnalyticsEvent("workspace_signup_completed");
      await reload();
    } catch (error) { setError(error instanceof Error ? error.message : "Unable to sign in."); }
    finally { setBusy(false); }
  }

  return <div className="entry-grid">
    <div className="entry-visual"><div className="entry-visual-content"><p className="eyebrow"><span className="status-dot"/> PRIVATE WORKSPACE</p><h1>{signup ? "Bring your Iceberg evidence into focus." : "Review the lake."}</h1>
      <p className="page-intro">Upload a metadata-only bundle, connect read-only monitoring, and keep your evidence in one place.</p><div className="entry-visual-diagram"><span>ICEBERG METADATA</span><i/><span>OBSERVED OBJECTS</span><i/><span>SIGNED WORKPAPER</span></div><small><ShieldCheck size={14}/> Scoped inspection · replayable results</small></div></div>
    {reset ? <PasswordReset onClose={() => {setReset(false); void reload();}}/> : <form className="surface form-stack" onSubmit={submit}>
      <h2>{signup ? "Create an account" : "Sign in"}</h2>
      {signup && initialPlan && <p className="inline-note">Selected plan: <strong>{planNames[initialPlan]}</strong>. You can review the plan and checkout total before confirming payment.</p>}
      {signup && <label>Workspace name<input name="workspace" minLength={2} maxLength={100} required/></label>}
      <label>Email<input name="email" type="email" autoComplete="email" required/></label>
      <label>Password<input name="password" type="password" minLength={12} maxLength={128}
        autoComplete={signup ? "new-password" : "current-password"} required/></label>
      {signup && <label className="honey" aria-hidden="true">Website<input name="website" tabIndex={-1} autoComplete="off"/></label>}
      {signup && <label className="check legal-acceptance"><input name="legal_acceptance" type="checkbox" required/> <span>I agree to the <Link href="/terms" target="_blank">Terms</Link> and acknowledge the <Link href="/privacy" target="_blank">Privacy notice</Link>.</span></label>}
      <button className="button solid" disabled={busy}>{signup ? "Create workspace" : "Sign in"} <ArrowRight size={17}/></button>
      {github === true && <button type="button" className="button outline-button" onClick={() => {
        const acceptance = signup ? document.querySelector<HTMLInputElement>('input[name="legal_acceptance"]') : null;
        if (signup && !acceptance?.checked) {
          acceptance?.reportValidity();
          return;
        }
        const oauthUrl = new URL("/api/auth/github", window.location.origin);
        if (signup) {
          oauthUrl.searchParams.set("signup", "true");
          oauthUrl.searchParams.set("legal_acceptance", "true");
          const source = campaignSource();
          if (source) oauthUrl.searchParams.set("campaign_source", source);
        }
        window.location.assign(oauthUrl.href);
      }}><Github size={17} aria-hidden="true"/> Continue with GitHub</button>}
      {github === false && <p className="inline-note" role="status">GitHub sign-in is currently unavailable. Use your email and password, or contact us if you need help accessing your workspace.</p>}
      <button className="button plain compact" type="button" onClick={() => { setSignup(!signup); setError(""); }}>
        {signup ? "Already have an account? Sign in" : "Create a workspace"}</button>
      {!signup && <button className="button plain compact" type="button" onClick={() => setReset(true)}>Forgot password?</button>}
      {error && <p className="errors" role="alert">{error}</p>}
    </form>}
  </div>;
}

type BillingReturn = "return" | "cancel";

export function Workspace({ initialSignup = false, initialPlan, billingReturn }: { initialSignup?: boolean; initialPlan?: PlanId; billingReturn?: BillingReturn }) {
  const router = useRouter();
  const [user, setUser] = useState<Person | null | undefined>(undefined);
  const [authError, setAuthError] = useState("");
  const [resetLink, setResetLink] = useState(false);
  useEffect(() => {
    const hash = new URLSearchParams(window.location.hash.slice(1));
    const invitation = hash.get("invite");
    if (invitation && /^[A-Za-z0-9_-]{40,100}$/.test(invitation)) {
      sessionStorage.setItem("bergscope-invite", invitation);
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
    }
    void Promise.resolve().then(() => setResetLink(hash.has("reset")));
  }, []);
  const reload = useCallback(async () => {
    try {
      setUser(await api<Person>("auth/me"));
      setAuthError("");
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setUser(null);
        setAuthError("");
      } else {
        setAuthError(sessionUnavailableMessage(error));
      }
    }
  }, []);
  useEffect(() => {
    let active = true;
    void api<Person>("auth/me").then(person => {
      if (active) { setUser(person); setAuthError(""); }
    }, error => {
      if (!active) return;
      if (error instanceof ApiError && error.status === 401) setUser(null);
      else setAuthError(sessionUnavailableMessage(error));
    });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    if (user && initialSignup && window.location.pathname === "/workspace/signup") {
      router.replace(`/workspace${window.location.search}`);
    }
  }, [user, initialSignup, router]);
  if (authError && (user === undefined || user === null)) return <div className="workspace-loading workspace-auth-unavailable" role="alert">
    <div><ShieldCheck size={24} aria-hidden="true"/><h1>Workspace temporarily unavailable</h1>
      <p>{authError} Your sign-in state has not been changed. Try again in a moment.</p>
      <button type="button" className="button outline-button compact" onClick={() => void reload()}>Retry connection</button>
    </div>
  </div>;
  if (user === undefined) return <div className="workspace-loading" role="status">
    <span className="workspace-loading-indicator" aria-hidden="true"/>Loading workspace…
  </div>;
  if (!user || resetLink) return <Login reload={async () => {setResetLink(false); await reload();}} initialSignup={initialSignup} initialPlan={initialPlan}/>;
  return <Account user={user} reload={reload} initialPlan={initialPlan} billingReturn={billingReturn}/>;
}

function Account({ user, reload, initialPlan, billingReturn }: { user: Person; reload: () => Promise<void>; initialPlan?: PlanId; billingReturn?: BillingReturn }) {
  const [workspace, setWorkspace] = useState(user.workspaces[0]?.id ?? "");
  const [workspaceName, setWorkspaceName] = useState(user.workspaces[0]?.name ?? "");
  const [workspaceNameError, setWorkspaceNameError] = useState("");
  const [workspaceNameSaved, setWorkspaceNameSaved] = useState(false);
  const preferenceKey = "bergscope-workspace:" + user.email;
  useEffect(() => {
    let active = true;
    try {
      const saved = localStorage.getItem(preferenceKey);
      if (saved && user.workspaces.some(item => item.id === saved)) {
        void Promise.resolve().then(() => {
          if (!active) return;
          setWorkspace(saved);
          setWorkspaceName(user.workspaces.find(item => item.id === saved)?.name ?? "");
        });
      }
    } catch { /* Storage may be disabled. */ }
    return () => { active = false; };
  }, [preferenceKey, user.workspaces]);
  function chooseWorkspace(id: string) {
    setWorkspace(id);
    setWorkspaceName(user.workspaces.find(item => item.id === id)?.name ?? "");
    setWorkspaceNameError("");
    setWorkspaceNameSaved(false);
    try { localStorage.setItem(preferenceKey, id); } catch { /* Selection still works for this visit. */ }
  }
  const [inviteError, setInviteError] = useState("");
  const [inviteToken, setInviteToken] = useState("");
  useEffect(() => {
    const token = new URLSearchParams(window.location.hash.slice(1)).get("invite") || sessionStorage.getItem("bergscope-invite") || "";
    if (/^[A-Za-z0-9_-]{40,100}$/.test(token)) {
      sessionStorage.setItem("bergscope-invite", token);
      void Promise.resolve().then(() => setInviteToken(token));
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
    }
  }, []);
  const current = user.workspaces.find(item => item.id === workspace) ?? user.workspaces[0];
  const account = <div className="workspace-account">
    <div className="workspace-top">
      <div><p className="eyebrow">PRIVATE WORKSPACE</p><h1>{current?.name ?? "Workspace"}</h1></div>
      <div className="workspace-switch">
        <label>Workspace<select value={current?.id ?? ""} onChange={event => chooseWorkspace(event.target.value)}>
          {user.workspaces.map(item => <option key={item.id} value={item.id}>{item.name} · {item.role}</option>)}
        </select></label>
        <button className="button outline-button compact" onClick={async () => { await api("auth/logout", jsonPost({})); await reload(); }}>
          <LogOut size={16}/> Sign out</button>
      </div>
    </div>
    {current?.role === "owner" && <details className="surface invite-panel">
      <summary>Workspace profile</summary>
      <form className="form-stack" onSubmit={async event => {
        event.preventDefault();
        setWorkspaceNameError(""); setWorkspaceNameSaved(false);
        try {
          await api(`workspaces/${current.id}/profile`, {
            method: "PUT", headers: { "content-type": "application/json" },
            body: JSON.stringify({ name: workspaceName.trim() }),
          });
          await reload();
          setWorkspaceNameSaved(true);
        } catch (error) {
          setWorkspaceNameError(error instanceof Error ? error.message : "Workspace name could not be saved.");
        }
      }}>
        <label>Workspace name<input value={workspaceName} onChange={event => { setWorkspaceName(event.target.value); setWorkspaceNameSaved(false); }} required minLength={2} maxLength={100}/></label>
        <button className="button outline-button compact" disabled={workspaceName.trim() === current.name || workspaceName.trim().length < 2}>Save workspace name</button>
        {workspaceNameSaved && <p className="inline-note" role="status">Workspace name saved.</p>}
        {workspaceNameError && <p className="errors" role="alert">{workspaceNameError}</p>}
      </form>
    </details>}
    <details className="surface invite-panel"><summary>Accept a workspace invitation</summary>
      <form className="form-stack" onSubmit={event => {
        event.preventDefault(); const data = new FormData(event.currentTarget);
        setInviteError("");
        void api<{ workspace: string }>("invitations/accept", jsonPost({ token: value(data, "token") }))
          .then(async accepted => { sessionStorage.removeItem("bergscope-invite"); setInviteToken(""); await reload(); chooseWorkspace(accepted.workspace); })
          .catch((error: Error) => setInviteError(error.message));
      }}><label>Invitation token<input name="token" required minLength={30} value={inviteToken} onChange={event => setInviteToken(event.target.value)}/></label>
        <button className="button outline-button compact">Accept invitation</button>
        {inviteError && <p role="alert" className="errors">{inviteError}</p>}
      </form>
    </details>
  </div>;
  return current ? <WorkspaceDetail key={current.id} current={current} initialPlan={initialPlan} billingReturn={billingReturn} account={account}/> : account;
}
function WorkspaceDetail({ current, initialPlan, billingReturn, account }: { account: React.ReactNode; current: Membership; initialPlan?: PlanId; billingReturn?: BillingReturn }) {
  const root = "workspaces/" + current.id + "/";
  const admin = current.role !== "member";
  const owner = current.role === "owner";
  const [runs, setRuns] = useState<Run[]>([]);
  const [runActivity, setRunActivity] = useState<RunActivity[]>([]);
  const [dashboardSummary, setDashboardSummary] = useState<DashboardSummary>();
  const [monitors, setMonitors] = useState<Monitor[]>([]);
  const submissionKeys = useRef(new Map<string, string>());
  const trackedCompletions = useRef(new Set<string>());
  const [historySearch, setHistorySearch] = useState("");
  const [historyStatus, setHistoryStatus] = useState("all");
  const [historyOffset, setHistoryOffset] = useState(0);
  const [historyRows, setHistoryRows] = useState<Run[] | null>(null);
  const [historyError, setHistoryError] = useState("");
  const [monitorHistory, setMonitorHistory] = useState<{ id: string; rows: MonitorSnapshot[]; offset: number } | null>(null);
  const [alerts, setAlerts] = useState<Notice[]>([]);
  const [incidents, setIncidents] = useState<AlertIncident[]>([]);
  const [notificationPreference, setNotificationPreference] = useState<NotificationPreference>();
  const [alertDeliveries, setAlertDeliveries] = useState<AlertDelivery[]>([]);
  const [deliveryOffset, setDeliveryOffset] = useState(0);
  const [olderDeliveries, setOlderDeliveries] = useState<AlertDelivery[]>([]);
  const [deliveryMore, setDeliveryMore] = useState(true);
  const [team, setTeam] = useState<TeamMember[]>([]);
  const [tokens, setTokens] = useState<Token[]>([]);
  const [billing, setBilling] = useState<Billing>();
  const [billingReturnStatus, setBillingReturnStatus] = useState<"checking" | "confirmed" | "not_confirmed">("checking");
  const [analytics, setAnalytics] = useState<Analytics>();
  const [selected, setSelected] = useState("");
  const [result, setResult] = useState<RunResult>();
  const [status, setStatus] = useState("");
  const [uploading, setUploading] = useState(false);
  const [dataReady, setDataReady] = useState(false);
  const [lastRefreshed, setLastRefreshed] = useState<Date | null>(null);
  const [refreshIssues, setRefreshIssues] = useState<string[]>([]);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [iam, setIam] = useState("");
  const [principal, setPrincipal] = useState("");
  const [trust, setTrust] = useState("");
  const [trustBusy, setTrustBusy] = useState(false);
  const [preflight, setPreflight] = useState<PreflightResult | null>(null);
  const [cliHandoff, setCliHandoff] = useState<ReturnType<typeof makeLocalSubmit> | null>(null);
  const [cliCopied, setCliCopied] = useState(false);
  const [createdKey, setCreatedKey] = useState("");
  const [invitation, setInvitation] = useState("");
  const [pendingInvitations, setPendingInvitations] = useState<PendingInvitation[]>([]);
  const [reviewQueue, setReviewQueue] = useState<ReviewQueueItem[] | null>(null);
  const [queueView, setQueueView] = useState<"mine" | "unassigned" | "all">("mine");
  const [queueStatus, setQueueStatus] = useState("pending_work");
  const [queueInactiveHours, setQueueInactiveHours] = useState(0);
  const [queueOffset, setQueueOffset] = useState(0);
  const [queueError, setQueueError] = useState("");
  const [queueRevision, setQueueRevision] = useState(0);
  const [olderIncidents, setOlderIncidents] = useState<AlertIncident[]>([]);
  const [incidentOffset, setIncidentOffset] = useState(100);
  const [moreIncidents, setMoreIncidents] = useState(true);
  const [tab, setTab] = useState<PageId>(owner && (initialPlan || billingReturn) ? "billing" : "overview");
  const [runIntent, setRunIntent] = useState<"upload" | "new" | null>(null);
  useEffect(() => {
    if (tab !== "runs" || !runIntent) return;
    const target = document.getElementById(runIntent === "upload" ? "workspace-bundle-input" : "workspace-run-start");
    target?.focus();
    target?.scrollIntoView({ block: "nearest" });
  }, [tab, runIntent]);
  useEffect(() => {
    const sync = () => {
      const page = new URLSearchParams(window.location.hash.slice(1)).get("page") as PageId | null;
      if (page && workspacePages.includes(page)) setTab(page);
      else if (!initialPlan && !billingReturn) setTab("overview");
    };
    sync();
    window.addEventListener("popstate", sync);
    window.addEventListener("hashchange", sync);
    return () => {
      window.removeEventListener("popstate", sync);
      window.removeEventListener("hashchange", sync);
    };
  }, [initialPlan, billingReturn]);
  function navigate(next: PageId) {
    setTab(next);
    const hash = new URLSearchParams({ page: next });
    if (window.location.hash !== "#" + hash) {
      window.history.pushState(null, "", window.location.pathname + window.location.search + "#" + hash);
    }
    window.scrollTo(0, 0);
  }

  const refresh = useCallback(async () => {
    const load = async <T,>(path: string, update: (data: T) => void) => {
      try { update(await api<T>(root + path)); return null; }
      catch { return path.split("?")[0]; }
    };
    const results = await Promise.all([
      load("scans", setRuns), load("scans/activity?days=90", setRunActivity),
      load("dashboard/summary", setDashboardSummary), load("monitors", setMonitors),
      load("alerts", setAlerts), load("alert-incidents", setIncidents), load("members", setTeam),
      load("notification-preferences", setNotificationPreference),
      ...(admin ? [load("keys", setTokens), load("analytics", setAnalytics), load("alert-deliveries", setAlertDeliveries)] : []),
      ...(owner ? [load("billing", setBilling), load("invitations", setPendingInvitations)] : []),
    ]);
    const failed = results.filter((path): path is string => path !== null);
    setRefreshIssues(failed);
    setDataReady(!failed.includes("scans") && !failed.includes("monitors"));
    if (failed.length < results.length) setLastRefreshed(new Date());
  }, [root, admin, owner]);

  useEffect(() => { void Promise.resolve().then(refresh).catch((error: Error) => setError(error.message)); }, [refresh]);
  useEffect(() => {
    const timer = window.setInterval(() => {
      setRefreshing(true);
      void refresh().catch((error: Error) => setError(error.message)).finally(() => setRefreshing(false));
    }, 30_000);
    return () => window.clearInterval(timer);
  }, [refresh]);
  useEffect(() => {
    if (!owner || billingReturn !== "return") return;
    let active = true;
    let attempts = 0;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const latest = await api<Billing>(root + "billing");
        if (!active) return;
        setBilling(latest);
        const confirmed = latest.paidAccess;
        if (confirmed) { setBillingReturnStatus("confirmed"); return; }
        if (++attempts >= 8) { setBillingReturnStatus("not_confirmed"); return; }
      } catch {
        if (!active) return;
        if (++attempts >= 8) { setBillingReturnStatus("not_confirmed"); return; }
      }
      timer = setTimeout(() => { void poll(); }, 2500);
    };
    void poll();
    return () => { active = false; clearTimeout(timer); };
  }, [billingReturn, owner, root]);
  useEffect(() => {
    if (!selected) return;
    let active = true;
    let polling: ReturnType<typeof setInterval> | undefined;
    const stream = new EventSource("/api/" + root + "scans/" + selected + "/stream");
    const load = () => api<RunResult>(root + "scans/" + selected).then((data) => {
      if (!active) return;
      if (data.status === "completed" && data.report && data.report.payload.source !== "Synthetic sandbox" &&
        !trackedCompletions.current.has(selected)) {
        trackedCompletions.current.add(selected);
        trackAnalyticsEvent("workspace_report_completed");
      }
      setResult(data); setStatus(data.status);
      if (data.status === "completed" || data.status === "failed") {
        stream.close(); clearInterval(polling);
      }
    }).catch((error: Error) => { if (active) setError(error.message); });
    void load();
    stream.onerror = () => {
      if (!active || polling) return;
      stream.close();
      void load();
      polling = setInterval(() => { void load(); }, 5000);
    };
    stream.addEventListener("scan", (event: MessageEvent<string>) => {
      const data = JSON.parse(event.data) as RunResult;
      setStatus(data.status);
      if (data.status === "completed" || data.status === "failed") {
        void load();
        void refresh().catch((error: Error) => setError(error.message));
        stream.close();
      }
    });
    return () => { active = false; stream.close(); clearInterval(polling); };
  }, [selected, root, refresh]);

  async function perform(action: () => Promise<void>) {
    setError(""); setMessage("");
    try { await action(); }
    catch (error) { setError(error instanceof Error ? error.message : "Request failed."); }
  }

  function selectRun(id: string) { setResult(undefined); setStatus("loading"); setSelected(id); }

  function submissionKey(input: string) {
    let key = submissionKeys.current.get(input);
    if (!key) { key = crypto.randomUUID(); submissionKeys.current.set(input, key); }
    return key;
  }

  function retryRun(run: Run) {
    if (!window.confirm("Queue a new run using the retained inputs? An accepted retry uses one monthly run and preserves the original failure. Confirm that the cause has been resolved first.")) return;
    void perform(async () => {
      const input = "retry:" + run.id;
      const next = await api<{ id: string }>(root + "scans/" + run.id + "/retry", {
        ...jsonPost({}), headers: { "content-type": "application/json", "idempotency-key": submissionKey(input) },
      });
      submissionKeys.current.delete(input);
      selectRun(next.id);
      navigate("runs");
      await refresh();
      setMessage("Retry queued as a new evidence run.");
    });
  }

  function deleteRun(run: Run) {
    void perform(async () => {
      const impact = await api<{ deletable: boolean; protected_incident_history: boolean; public_receipt: boolean; review: boolean; alerts: number; incidents: number; monitor_run: boolean }>(
        root + "scans/" + run.id + "/deletion-impact",
      );
      if (impact.protected_incident_history) {
        setMessage("This run anchors an incident with other evidence and cannot be deleted.");
        return;
      }
      if (!impact.deletable) { setMessage("Wait for this run to finish before deleting it."); return; }
      const accepted = window.confirm(
        `Permanently delete this run and its bundle and report?\n\nLinked review: ${impact.review ? "will be removed" : "none"}. Alert records: ${impact.alerts}. Incidents currently linked to this run: ${impact.incidents}; these will be removed. Monitor history: ${impact.monitor_run ? "affected" : "no linked monitor"}.\n\n${impact.public_receipt ? "A published fingerprint receipt remains public. " : ""}Downloaded copies cannot be recalled. A limited usage/activity record may remain. Deleting a customer scan does not refund a charged allowance; exact official sample bundles do not consume one.`,
      );
      if (!accepted) return;
      const result = await api<{ deleted: boolean; public_receipt_remains: boolean }>(
        root + "scans/" + run.id, { method: "DELETE" },
      );
      if (selected === run.id) { setSelected(""); setResult(undefined); setStatus(""); }
      await refresh();
      setMessage(result.public_receipt_remains
        ? "Evidence run and source bundle deleted. Its published fingerprint receipt remains public. A limited usage/activity record may remain."
        : "Evidence run and source bundle deleted. A limited usage/activity record may remain; deleting a customer scan does not refund its charged allowance.");
    });
  }

  function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (uploading) return;
    const form = new FormData(event.currentTarget);
    const file = form.get("bundle");
    if (!(file instanceof File) || !file.size) return;
    let rates: Record<string, string | number> = {};
    const otherRates = value(form, "otherRates");
    if (otherRates) {
      try {
        const parsed: unknown = JSON.parse(otherRates);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed) ||
          Object.values(parsed).some(rate => (typeof rate !== "number" && typeof rate !== "string") ||
            String(rate).trim() === "" || !Number.isFinite(Number(rate)) || Number(rate) < 0 || Number(rate) > 100)) throw new Error();
        rates = parsed as Record<string, string | number>;
      } catch { setError("Enter a JSON object mapping storage classes to rates between 0 and 100."); return; }
    }
    const options = { rates: { ...rates, STANDARD: value(form, "standardRate") }, rate_unit: value(form, "rateUnit"),
      minimum_age_hours: Number(value(form, "minimumAge")), lifecycle_pending: form.get("pending") === "on" };
    void perform(async () => {
      setUploading(true);
      try {
          // File names and timestamps can collide across different exports. Bind retries to bytes.
          if (file.size > 32 * 1024 ** 2) throw new Error("Metadata ZIP must be 32 MiB or smaller.");
          const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
          const input = "file:" + Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("") + JSON.stringify(options);
        const data = await api<{ id: string; synthetic_sample: boolean }>(root + "scans/bundle", {
          method: "POST", headers: { "content-type": "application/zip", "idempotency-key": submissionKey(input),
            "x-bergscope-analysis-options": JSON.stringify(options) }, body: file,
        });
        submissionKeys.current.delete(input);
        trackAnalyticsEvent("evidence_run_accepted", {
          capture_method: "offline_bundle",
          synthetic_sample: data.synthetic_sample,
        });
        selectRun(data.id); await refresh();
      } finally { setUploading(false); }
    });
  }

  function live(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = new FormData(event.currentTarget);
    const action = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value");
    const catalog = value(input, "catalog");
    const selection = value(input, "selection");
    const otherRates = value(input, "otherRates");
    let parsedSelection: unknown = null;
    let rates: Record<string, string | number> = {};
    if (selection) {
      try { parsedSelection = JSON.parse(selection); }
      catch { setError("Enter a valid JSON baseline selector."); return; }
    }
    if (otherRates) {
      try {
        const parsed: unknown = JSON.parse(otherRates);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed) ||
          Object.values(parsed).some(rate => (typeof rate !== "number" && typeof rate !== "string") ||
            String(rate).trim() === "" || !Number.isFinite(Number(rate)) || Number(rate) < 0 || Number(rate) > 100)) throw new Error();
        rates = parsed as Record<string, string | number>;
      } catch { setError("Enter a JSON object mapping storage classes to rates between 0 and 100."); return; }
    }
    const config = {
      connection: value(input, "connection"), region: value(input, "region"),
      role_arn: value(input, "role") || null, catalog: catalog || null, namespaces: lines(input, "namespaces"),
      scope: { bucket: value(input, "bucket"), prefix: value(input, "prefix") },
      metadata: lines(input, "metadata"), baseline: lines(input, "baseline"), targets: lines(input, "targets"),
      selection: parsedSelection,
      ownership_complete: input.get("ownership") === "on",
      confirm_no_active_tables: input.get("emptyScope") === "on",
      options: { rates: { ...rates, STANDARD: value(input, "rate") }, rate_unit: value(input, "rateUnit"),
        lifecycle_pending: input.get("pending") === "on" },
    };
    void perform(async () => {
      if (action === "preflight") {
        const result = await api<PreflightResult>(root + "preflight", jsonPost(config));
        setPreflight(result);
        const hasFailure = result.checks.some(check => check.status === "fail");
        const hasWarning = result.checks.some(check => check.status === "warning");
        setMessage(hasFailure ? "Preflight found issues to resolve before scanning."
          : hasWarning ? "Preflight completed with review notes."
            : "Read-only preflight passed.");
        return;
      }
      if (action === "policy") { setIam(JSON.stringify(await api("iam", jsonPost(config)), null, 2)); return; }
      if (action === "monitor") {
        await api(root + "monitors", jsonPost({ name: value(input, "name") || config.scope.prefix,
          schedule_hours: Number(value(input, "hours")), storage_alert_min_bytes: Number(value(input, "alertMin") || 0), config }));
        trackAnalyticsEvent("catalog_monitor_scheduled", { connection_type: config.connection });
        setMessage("Monitor scheduled."); await refresh(); return;
      }
      const inputKey = "live:" + JSON.stringify(config);
      const data = await api<{ id: string }>(root + "scans/live", {
        ...jsonPost(config), headers: { "content-type": "application/json", "idempotency-key": submissionKey(inputKey) },
      });
      submissionKeys.current.delete(inputKey);
      trackAnalyticsEvent("evidence_run_accepted", {
        capture_method: "live_scan", connection_type: config.connection, synthetic_sample: false,
      });
      navigate("runs"); selectRun(data.id); await refresh();
    });
  }

  useEffect(() => {
    if (tab !== "runs" && tab !== "reports") return;
    let active = true;
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams({ offset: String(historyOffset), search: historySearch,
        status: tab === "reports" ? "completed" : historyStatus });
      void api<Run[]>(root + "scans?" + params).then(rows => {
        if (active) { setHistoryRows(rows); setHistoryError(""); }
      }).catch((error: Error) => { if (active) setHistoryError(error.message); });
    }, 200);
    return () => { active = false; window.clearTimeout(timer); };
  }, [tab, root, historyOffset, historySearch, historyStatus, runs]);
  const listed = historyRows ?? (tab === "reports" ? runs.filter(run => run.status === "completed") : runs);
  useEffect(() => {
    if (tab !== "reports") return;
    let active = true;
    void api<ReviewQueueItem[]>(root + `review-queue?mine=${queueView === "mine"}&unassigned=${queueView === "unassigned"}&status=${queueStatus}&inactive_hours=${queueInactiveHours}&offset=${queueOffset}`).then(items => {
      if (active) { setReviewQueue(items); setQueueError(""); }
    }).catch((error: Error) => { if (active) setQueueError(error.message); });
    return () => { active = false; };
  }, [tab, root, queueView, queueStatus, queueInactiveHours, queueOffset, queueRevision]);
  const openAlerts = dashboardSummary?.incidents?.active;
  const visibleIncidents = [...incidents, ...olderIncidents.filter(item => !incidents.some(current => current.id === item.id))];
  return <Dashboard {...{tab, current, runs, billing, runActivity, dataReady, lastRefreshed, refreshing}}
    unavailable={refreshIssues}
    aggregate={dashboardSummary}
    alert={incidents.find(i => i.status !== "resolved")?.kind}
    monitors={monitors.filter(m => m.enabled && m.scope_state === "allowed").length}
    go={navigate}
    startRun={upload => { setRunIntent(upload ? "upload" : "new"); navigate("runs"); }}
    refresh={() => {setRefreshing(true); void perform(refresh).finally(() => setRefreshing(false));}}
    view={id => {if (id !== selected) selectRun(id); navigate("reports");}}>
    {tab === "settings" && account}
    <div aria-live="polite">{refreshIssues.length > 0 && <p className="inline-note" role="status">Some workspace data could not be refreshed ({refreshIssues.join(", ")}). Displayed values may be out of date. Use Refresh to try again.</p>}{error && <p className="errors" role="alert">{error}</p>}{message && <p className="inline-note">{message}</p>}</div>
    {(tab === "runs" || tab === "reports") && <>
      {tab === "reports" && <CompareEvidence runs={[...listed, ...runs.filter(run => !listed.some(item => item.id === run.id))]} root={root}/>}
      {tab === "reports" && <section className="surface"><h2>Review queue</h2>
        <button className="button outline-button compact" onClick={() => { setReviewQueue(null); setQueueError(""); setQueueRevision(n => n + 1); }}>Refresh queue</button>
        <label>Show<select value={queueView} onChange={event => {
          setReviewQueue(null); setQueueError(""); setQueueOffset(0); setQueueView(event.target.value as "mine" | "unassigned" | "all");
        }}><option value="mine">Assigned to me</option><option value="unassigned">Unassigned</option><option value="all">All assignees</option></select></label>
        <label>Review status<select value={queueStatus} onChange={event => {
          setReviewQueue(null); setQueueError(""); setQueueOffset(0); setQueueStatus(event.target.value);
        }}><option value="pending_work">Needs review</option><option value="pending">Pending</option>
          <option value="more_evidence">More evidence requested</option><option value="approved">Approved</option>
          <option value="rejected">Rejected</option><option value="all">All statuses</option></select></label>
        <label>Last updated<select value={queueInactiveHours} onChange={event => {
          setReviewQueue(null); setQueueError(""); setQueueOffset(0); setQueueInactiveHours(Number(event.target.value));
        }}><option value={0}>Any time</option><option value={24}>At least 24 hours ago</option>
          <option value={72}>At least 3 days ago</option><option value={168}>At least 7 days ago</option></select></label>
        {queueError ? <p role="alert" className="errors">{queueError}</p> : reviewQueue === null ? <p>Loading review queue…</p> :
          reviewQueue.length ? reviewQueue.map(item => <button key={item.id} className="run-row run-row-open" onClick={() => {
            if (selected !== item.run_id) selectRun(item.run_id);
            document.getElementById("workspace-selected-report")?.scrollIntoView({ behavior: "smooth", block: "start" });
          }}><span>{item.status.replaceAll("_", " ")} · {item.assigned_to_email || "Unassigned"}
            <small>Updated {new Date(item.updated_at).toLocaleString()} · {item.report_fingerprint.slice(0, 12)}</small></span><ArrowRight size={16}/></button>) :
            <p>No reviews match these filters.</p>}
        <div className="inline-actions">{queueOffset > 0 && <button className="button outline-button compact" onClick={() => { setReviewQueue(null); setQueueOffset(Math.max(0, queueOffset - 100)); }}>Previous</button>}
          {reviewQueue?.length === 100 && <button className="button outline-button compact" onClick={() => { setReviewQueue(null); setQueueOffset(queueOffset + 100); }}>Next</button>}</div>
      </section>}
      <div className="workspace-grid">
        {tab === "runs" && <form className="surface form-stack" onSubmit={upload}>
          <h2 id="workspace-run-start" tabIndex={-1}>Upload an offline bundle</h2>
          <p>Capture Iceberg metadata and object-version inventory with the Inspector CLI.</p>
          {runIntent === "new" && admin && <p>For a connected cloud scan, <button type="button" className="button plain compact" onClick={() => navigate("monitor")}>open catalog monitors</button> to check your read-only scope.</p>}
          <label>Metadata ZIP<input id="workspace-bundle-input" name="bundle" type="file" accept=".zip,application/zip" required/></label>
          <div className="field-grid">
            <label>Standard storage rate (USD)<input name="standardRate" type="number" min="0" max="100" step="any" defaultValue="0.023" required/></label>
            <label>Rate unit<select name="rateUnit" defaultValue="GiB"><option value="GiB">GiB-month</option><option value="GB">GB-month</option></select></label>
            <label>Minimum object age (hours)<input name="minimumAge" type="number" min="0" max="8760" defaultValue="24" required/></label>
          </div>
          <label>Other storage-class rates (optional JSON)<textarea name="otherRates" placeholder='{"STANDARD_IA":"0.0125","GLACIER":"0.0036"}'/></label>
          <label className="checkbox-label"><input name="pending" type="checkbox"/> Lifecycle processing is pending</label>
          <p>Rates and age are recorded in the signed report. Unpriced storage classes remain visible and are excluded from the cost estimate.</p>
          <button className="button solid compact" disabled={uploading}><Upload size={16}/> {uploading ? "Uploading…" : "Queue analysis"}</button>
          <Link href="/api/demo/polaris/bundle" download prefetch={false}>Download a sample bundle</Link>
        </form>}
        <div className="surface"><h2>Run history</h2>
          <div className="field-grid">
            <label>Search run ID or scope<input type="search" value={historySearch} onChange={event => {
              setHistorySearch(event.target.value); setHistoryOffset(0); setHistoryRows(null);
            }}/></label>
            {tab === "runs" && <label>Status<select value={historyStatus} onChange={event => {
              setHistoryStatus(event.target.value); setHistoryOffset(0); setHistoryRows(null);
            }}>{["all", "queued", "running", "completed", "failed"].map(status => <option key={status}>{status}</option>)}</select></label>}
          </div>
          {historyError && <p role="alert" className="errors">{historyError}</p>}
          {listed.length ? <div className="dashboard-list">{listed.map(run => <div key={run.id} className="run-history-row">
            <button className="run-row run-row-open" onClick={() => {if (selected !== run.id) selectRun(run.id);}}>
              <span>{run.kind} <small>{new Date(run.created_at).toLocaleString()}</small>
                {run.status === "queued" && !!run.retry_count && run.retry_after &&
                  <small>Retry {run.retry_count} scheduled after {new Date(run.retry_after).toLocaleString()}</small>}
              </span><strong>{run.status}</strong></button>
            {run.status === "failed" && <div className="run-recovery">
              {run.error && <small>{run.error}</small>}<RunRecovery error={run.error} navigate={navigate} role={current.role} runId={run.id}/>
            </div>}
            {admin && run.status === "failed" && <button type="button" className="button outline-button compact" onClick={() => retryRun(run)}>Retry</button>}
            {admin && run.status !== "queued" && run.status !== "running" && <button type="button" className="run-delete" aria-label={`Delete ${run.kind} run from ${new Date(run.created_at).toLocaleString()}`} onClick={() => deleteRun(run)}><Trash2 size={15}/><span>Delete</span></button>}
          </div>)}</div> :
            <p>{historySearch || historyStatus !== "all" ? "No runs match these filters." : "No evidence runs in this view yet."}</p>}
          <div className="inline-actions">
            {historyOffset > 0 && <button className="button outline-button compact" onClick={() => {
              setHistoryOffset(Math.max(0, historyOffset - 100)); setHistoryRows(null);
            }}>Previous</button>}
            {listed.length === 100 && <button className="button outline-button compact" onClick={() => {
              setHistoryOffset(historyOffset + 100); setHistoryRows(null);
            }}>Older runs</button>}
          </div>
        </div>
      </div>
      {selected && <div id="workspace-selected-report" className="surface workspace-report">
        <div className="report-header"><h2>Evidence run</h2><span role="status">{status}</span></div>
        {result?.status === "failed" && <><p role="alert">{result.error || "This run failed."}</p><RunRecovery error={result.error} navigate={navigate} role={current.role}/></>}
        <Link className="button outline-button compact" href={"/contact?context=evidence-review&run=" + encodeURIComponent(selected)}>
          Get help with this run</Link>
        {result?.status === "completed" && <RunFeedback key={selected} endpoint={root + "scans/" + selected + "/feedback"}/>}
        {result?.report && <>
          <ReportView key={result.report.fingerprint} report={result.report} exportBase={"/api/" + root + "scans/" + selected + "/export"}/>
          <div className="inline-actions">
            <a className="button outline-button compact" href={"/api/" + root + "scans/" + selected + "/export/bundle"}>Download replay bundle</a>
            {admin && <button className="button outline-button compact" onClick={() => void perform(async () => {
              await api(root + "scans/" + selected + "/publish", jsonPost({})); setMessage("Fingerprint receipt published."); })}>Publish fingerprint receipt</button>}
          </div>
          <ReportReview root={root} runId={selected} report={result.report} admin={admin} team={team}/>
        </>}
      </div>}
    </>}
    {tab === "runs" && dataReady && !runs.some(run => run.status === "completed" && run.source !== "Synthetic sandbox") && <details className="surface overview-onboarding">
      <summary>Complete your first evidence review</summary>
      <p>Start with a bounded, read-only scope. A completed report from your own scope will populate the overview with your results.</p>
      {runs.some(run => run.status === "completed" && run.source === "Synthetic sandbox") && <p className="inline-note">
        A synthetic report is available for practice. Connect your own scope or upload your own metadata to review customer evidence.
      </p>}
      <p>Need to learn the workflow first? Download a synthetic metadata bundle and upload it from Evidence runs. Official Bergscope sample bundles are free to practice with and do not inspect your cloud. Customer bundles and live captures use your monthly allowance.</p>
      <Link className="button outline-button compact" href="/api/demo/polaris/bundle" download prefetch={false}>
        <Download size={15}/> Download synthetic bundle</Link>
      <button type="button" className="button plain compact" onClick={() => { setRunIntent("upload"); navigate("runs"); }}>
        Open upload</button>
      <ol>
        <li>Prepare an Iceberg metadata bundle or check your cloud connection.
          <button className="button outline-button compact" onClick={() => navigate(admin ? "monitor" : "runs")}>
            {admin ? "Check connection" : "Open evidence runs"}</button></li>
        <li>Submit a scoped run and wait for the analysis to finish.
          <button className="button outline-button compact" onClick={() => navigate("runs")}>Open evidence runs</button></li>
        <li>Review coverage gaps, candidate versions and the signed report before making decisions.
          <button className="button outline-button compact" onClick={() => navigate("reports")}>Open reports</button></li>
      </ol>
    </details>}
    {tab === "monitor" && <>
      {admin && <form className="surface form-stack" onSubmit={live} onChange={() => setPreflight(null)}>
        <h2>Connect a read-only scope</h2><p>Use one dedicated prefix and list every current table owner for that prefix. Keep the workspace ID as the AWS role ExternalId. Live AWS scans also require Bergscope’s hosted AWS identity; if that is not enabled, use the Inspector CLI to create an offline bundle.</p>
        <code className="wrap">{current.id}</code>
        <div className="field-grid">
          <label>Connection<select name="connection"><option value="aws">AWS S3 / Glue</option><option value="minio">Operator-assigned MinIO</option></select></label>
          <label>AWS region<input name="region" defaultValue="us-east-1" required/></label>
          <label>Local AWS profile (optional)<input name="profile" placeholder="default"/><small>Used only by the customer-run CLI on your machine. Leave blank to use the standard AWS credential chain.</small></label>
          <label>Bucket<input name="bucket" required/></label><label>Literal prefix<input name="prefix" required/></label>
          <label>Read-only role ARN<input name="role"/></label><label>Glue catalog account ID<input name="catalog"/></label>
          <label>Glue namespaces (one per line)<textarea name="namespaces"/></label>
          <label>Current metadata S3 URIs (one per line)<textarea name="metadata"/></label>
          <label>Baseline metadata S3 URIs (one per line)<textarea name="baseline"/></label>
          <label>Explicit target S3 URIs (optional, one per line)<textarea name="targets"/></label>
          <label>Baseline table, partition or window selector (optional JSON)<textarea name="selection" placeholder='{"partition":{"day":"2026-10-01"}}'/>
            <small>Use a qualified catalog.namespace.table name for the table selector when names repeat across namespaces.</small></label>
          <label>Standard monthly storage rate in USD<input name="rate" type="number" min="0" step="0.00001" defaultValue="0.023" required/></label>
          <label>Billing unit<select name="rateUnit"><option value="GiB">GiB (AWS S3)</option><option value="GB">Decimal GB</option></select></label>
          <label>Other storage-class rates (optional JSON)<textarea name="otherRates" placeholder='{"STANDARD_IA":"0.0125"}'/></label>
          <label>Schedule interval (hours)<input name="hours" type="number" min="1" max="168" defaultValue="24" required/></label>
          <label>Minimum candidate bytes for storage alerts<input name="alertMin" type="number" min={0}
            max={Number.MAX_SAFE_INTEGER} step={1} defaultValue="0" required/>
            <small>Zero alerts on any positive candidate size. Other alert types are unaffected.</small></label>
          <label>Monitor name<input name="name" maxLength={100}/></label>
          <label className="check"><input name="ownership" type="checkbox"/> I verified all table owners for this prefix are included.</label>
          <label className="check"><input name="emptyScope" type="checkbox"/> I verified there are no active table owners in this dropped scope.</label>
          <label className="check"><input name="pending" type="checkbox"/> Lifecycle processing is still pending.</label>
        </div>
        <p>Preflight checks role access and the selected read path without queuing an analysis or retaining customer data.</p>
        <div className="inline-actions"><button className="button outline-button compact" value="preflight">Check connection</button>
          <button className="button solid compact" value="scan"><Cloud size={16}/> Run live scan</button>
          <button className="button outline-button compact" value="monitor">Schedule monitor</button>
          <button className="button outline-button compact" value="policy">Generate IAM policy</button></div>
        <details className="docs-callout cli-capture-guide">
          <summary>Run capture in your AWS environment</summary>
          <p>If hosted AWS access is unavailable, run the generated command in Bash on Linux, macOS or WSL, using the AWS credentials or role you already use from your machine or CI. The command uses this workspace and the scope entered above. It never includes an AWS credential or workspace API key.</p>
          <button type="button" className="button outline-button compact" onClick={event => {
            const form = event.currentTarget.form;
            if (!form) return;
            setCliHandoff(makeLocalSubmit(form, current.id)); setCliCopied(false);
          }}>Build my CLI command</button>
          {cliHandoff && ("error" in cliHandoff ? <p role="alert" className="errors">{cliHandoff.error}</p> : <div className="cli-handoff-result">
            <p>Install the CLI with <code>python -m pip install "git+https://github.com/lakhyach/bergscope.git"</code>. Then set <code>BERGSCOPE_API_KEY</code> to a workspace key with <code>scans:create</code> and <code>scans:read</code>. Read the key from a secret manager or enter it with a hidden prompt; do not put it in the command below. The selected local profile or your standard AWS credential chain must already have the scoped read-only permissions.</p>
            <pre>{cliHandoff.command}</pre>
            <div className="inline-actions">
              <button type="button" className="button outline-button compact" onClick={() => void navigator.clipboard.writeText(cliHandoff.command).then(() => setCliCopied(true)).catch(() => setCliCopied(false))}>Copy CLI command</button>
              <button type="button" className="button outline-button compact" onClick={() => {
                const url = URL.createObjectURL(new Blob([cliHandoff.options], { type: "application/json" }));
                const link = document.createElement("a"); link.href = url; link.download = "bergscope-analysis-options.json"; link.click();
                window.setTimeout(() => URL.revokeObjectURL(url), 1000);
              }}>Download analysis options</button>
              {!!cliHandoff.targets && <button type="button" className="button outline-button compact" onClick={() => {
                const url = URL.createObjectURL(new Blob([cliHandoff.targets], { type: "text/plain;charset=utf-8" }));
                const link = document.createElement("a"); link.href = url; link.download = "bergscope-targets.txt"; link.click();
                window.setTimeout(() => URL.revokeObjectURL(url), 1000);
              }}>Download target list</button>}
            </div>
            <small role="status">{cliCopied ? "Command copied. " : ""}The command and downloaded option files are created in your browser. Running it captures and uploads metadata, consumes one monthly run, and writes a locally verified signed report.</small>
          </div>)}
        </details>
        {preflight && <section className="preflight-results" aria-live="polite">
          <div className="report-header"><h3>Connection checks</h3><span>{preflight.readOnly ? "Read only" : ""}</span></div>
          <p>{preflight.ok ? "No blocking checks were found. Review warnings before starting a scan." :
            "Resolve the failed checks and run the connection check again."}</p>
          {preflight.checks.map(check => <div className={`preflight-check ${check.status}`} key={check.name}>
            <strong>{check.status === "pass" ? "Passed" : check.status === "warning" ? "Review" : "Action needed"}</strong>
            <span><b>{check.name}</b><small>{check.detail}</small></span>
          </div>)}
          {preflight.lifecycleProjection && <div className="inline-note"><strong>Possible lifecycle actions</strong>
            <p>{preflight.lifecycleProjection.overlappingRules} overlapping rules · {Object.entries(preflight.lifecycleProjection.possibleActions)
              .filter(([, count]) => count > 0).map(([action, count]) => `${action.replaceAll("_", " ")}: ${count}`).join(" · ") || "No recognized actions"}</p>
            <small>{preflight.lifecycleProjection.limitations} Counts describe configured actions, not affected objects or completed deletions.</small></div>}
          {preflight.lifecycleProjection?.sample && <div className="inline-note"><strong>Lifecycle schedule sample</strong>
            <p>{preflight.lifecycleProjection.sample.pastConfiguredAge} of {preflight.lifecycleProjection.sample.currentVersionsSampled} sampled current versions
              {" "}overlap a prefix-only age or date threshold.</p>
            {preflight.lifecycleProjection.sample.pastConfiguredAgeByAction && <p>
              Expiration · {preflight.lifecycleProjection.sample.pastConfiguredAgeByAction.current_expiration ?? 0}
              {" / "}Transitions · {preflight.lifecycleProjection.sample.pastConfiguredAgeByAction.transition ?? 0}
              <small>A version can overlap both actions. These counts do not establish eligibility or execution.</small>
            </p>}
            {preflight.lifecycleProjection.sample.noncurrentPastConfiguredAgeByAction && <p>
              Of {preflight.lifecycleProjection.sample.noncurrentVersionsEvaluated ?? 0} noncurrent versions with an observed successor,
              {" "}{preflight.lifecycleProjection.sample.noncurrentPastConfiguredAgeByAction.noncurrent_expiration ?? 0} overlap expiration age and
              {" "}{preflight.lifecycleProjection.sample.noncurrentPastConfiguredAgeByAction.noncurrent_transition ?? 0} overlap transition age.
              <small>Rules retaining a number of newer versions are excluded from this sample.</small>
            </p>}
            <small>{preflight.lifecycleProjection.sample.limitations}
              {preflight.lifecycleProjection.sample.listingTruncated && " The object listing was truncated."}
              {preflight.lifecycleProjection.sample.scheduleListTruncated && " The schedule list was truncated."}</small>
          </div>}
          {!!preflight.lifecycleProjection?.schedules?.length && <details className="inline-note">
            <summary>Review lifecycle schedules</summary>
            <p>These configured thresholds may apply within the prefix. Verify object age and filters in your storage console.</p>
            {preflight.lifecycleProjection.schedules.map((item, index) => <p key={index}>
              <strong>{item.action.replaceAll("_", " ")}</strong>{" · "}
              {Object.entries(item.schedule).map(([key, value]) => `${key}: ${String(value)}`).join(" · ") || "No threshold returned"}
              <small>{item.scope === "conditional" ? "Additional tag or size conditions apply" : "Prefix overlap only"}
                {item.prefix != null ? ` · Rule prefix: ${item.prefix || "(entire bucket)"}` : ""}</small>
            </p>)}
            {(preflight.lifecycleProjection.scheduleCount ?? 0) > 100 && <small>Showing the first 100 schedules.</small>}
          </details>}
          <button type="button" className="button outline-button compact" onClick={() => {
            const diagnostic = { generatedAt: new Date().toISOString(), readOnly: preflight.readOnly,
              checks: preflight.checks.map(({ name, status }) => ({ name, status })) };
            const url = URL.createObjectURL(new Blob([JSON.stringify(diagnostic, null, 2)], { type: "application/json" }));
            const link = document.createElement("a");
            link.href = url; link.download = "bergscope-connection-diagnostics.json"; link.click();
            setTimeout(() => URL.revokeObjectURL(url), 1000);
          }}>Download support diagnostics</button>
          <small>Includes check names and statuses only. Review the file before sharing it with support.</small>
        </section>}
        {iam && <><div className="docs-callout"><ShieldCheck size={17}/><p><strong>Permissions policy for your customer-owned read-only role.</strong> This JSON does not create the role trust policy or grant your caller permission to use <code>sts:AssumeRole</code>. Configure the role trust to allow your capture principal and require the workspace UUID as the external ID. The hosted scan path additionally requires Bergscope’s hosted AWS caller identity. For SSE-KMS encrypted metadata, the role may also need <code>kms:Decrypt</code> on the specific customer key; add that only after confirming the key ARN with your storage administrator.</p></div><pre>{iam}</pre><a className="button outline-button compact"
          href={"data:application/json;charset=utf-8," + encodeURIComponent(iam)} download="bergscope-readonly-policy.json">Download IAM policy</a></>}
        <section className="docs-callout">
          <ShieldCheck size={17}/><div><h3>Generate role trust policy</h3>
            <p>Enter the verified AWS account root or IAM role ARN of the capture caller. For hosted scans, obtain Bergscope’s caller ARN from support first. Prefer a specific role ARN where available.</p>
            <label>Verified caller ARN<input value={principal} onChange={event => { setPrincipal(event.target.value); setTrust(""); }}
              placeholder="arn:aws:iam::123456789012:role/capture"/></label>
            <button type="button" className="button outline-button compact" disabled={!principal.trim() || trustBusy}
              onClick={() => void perform(async () => {
                setTrustBusy(true);
                try {
                  const policy = await api(root + "trust-policy", jsonPost({ principal: principal.trim() }));
                  setTrust(JSON.stringify(policy, null, 2));
                } finally { setTrustBusy(false); }
              })}>Generate trust policy</button>
            {trust && <><pre>{trust}</pre><a className="button outline-button compact"
              href={"data:application/json;charset=utf-8," + encodeURIComponent(trust)}
              download="bergscope-role-trust.json">Download trust policy</a></>}
          </div>
        </section>
      </form>}
      <div className="workspace-grid">
        <div className="surface"><h2>Scheduled monitors</h2>
          {monitors.length ? monitors.map(monitor => <div className="run-row monitor-record" key={monitor.id}>
             <span>{monitor.name}<small>{monitor.scope_state === "needs_confirmation" ? "Paused · confirm the plan scope first" : monitor.scope_state === "outside_scope" ? "Paused · outside the active plan scope" : monitor.enabled ? "Every " + monitor.schedule_hours + " h" : "Disabled"}</small>
               <small>{monitor.enabled && monitor.scope_state === "allowed" ? "Next scheduled attempt: " + new Date(monitor.next_run).toLocaleString() : "Scheduling paused"} · Last attempt: {monitor.last_run_error?.startsWith("Monitor was not run because the monthly scan allowance is exhausted") ? "not run · plan limit" : monitor.last_run_status ?? "none yet"}{monitor.last_run_at ? ` · ${new Date(monitor.last_run_at).toLocaleString()}` : ""}</small>
               {monitor.scope_state !== "allowed" && <small className="history-warning">{monitor.scope_state === "needs_confirmation"
                 ? "A workspace owner can confirm the agreed prefix with a manual scan."
                 : <>This monitor is outside the agreed prefix. <Link href="/contact?context=plan-scope">Contact support to review the scope.</Link></>}</small>}
               {monitor.last_run_error && <><small className="history-warning">{monitor.last_run_error}</small>
                 <RunRecovery error={monitor.last_run_error} navigate={navigate} role={current.role}/></>}
               <small>Last successful scan: {monitor.last_success_at ? new Date(monitor.last_success_at).toLocaleString() : "none yet"}{monitor.last_failure_at ? ` · Last failure: ${new Date(monitor.last_failure_at).toLocaleString()}` : ""}</small>
             </span>
            <button className="button outline-button compact" onClick={() => void perform(async () => {
              if (monitorHistory?.id === monitor.id) { setMonitorHistory(null); return; }
              const rows = await api<MonitorSnapshot[]>(root + "monitors/" + monitor.id + "/history");
              setMonitorHistory({ id: monitor.id, rows, offset: 0 });
            })}>History</button>
            {admin && <details><summary>Edit schedule</summary><form className="form-stack" onSubmit={event => {
              event.preventDefault(); const form = new FormData(event.currentTarget);
              void perform(async () => {
                await api(root + "monitors/" + monitor.id + "/schedule", {
                  method: "PUT", headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ name: form.get("name"), schedule_hours: Number(form.get("hours")) }),
                });
                setMessage("Monitor schedule updated."); await refresh();
              });
            }}><label>Monitor name<input name="name" defaultValue={monitor.name} minLength={2} maxLength={100} required/></label>
              <label>Interval (hours)<input name="hours" type="number" defaultValue={monitor.schedule_hours} min={1} max={168} required/></label>
              <button className="button outline-button compact">Save schedule</button></form></details>}
            {admin && <details><summary>Storage alert threshold</summary><form className="form-stack" onSubmit={event => {
              event.preventDefault(); const form = new FormData(event.currentTarget);
              void perform(async () => {
                await api(root + "monitors/" + monitor.id + "/alert-threshold", {
                  method: "PUT", headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ storage_alert_min_bytes: Number(form.get("threshold")) }),
                });
                setMessage("Storage alert threshold updated."); await refresh();
              });
            }}><label>Minimum candidate bytes<input name="threshold" type="number" min={0} max={Number.MAX_SAFE_INTEGER}
              step={1} defaultValue={monitor.storage_alert_min_bytes ?? 0} required/></label>
              <p>Only positive candidate sizes at or above this threshold trigger storage alerts. Other alerts remain enabled.</p>
              <button className="button outline-button compact">Save threshold</button></form></details>}
            {admin && <details><summary>Edit source configuration</summary><form className="form-stack" onSubmit={event => {
              event.preventDefault(); const form = new FormData(event.currentTarget);
              let config: unknown;
              try { config = JSON.parse(String(form.get("config"))); }
              catch { setError("Enter valid configuration JSON."); return; }
              void perform(async () => {
                await api(root + "monitors/" + monitor.id + "/config", {
                  method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(config),
                });
                setMessage("Source configuration updated. Monitor history is preserved."); await refresh();
              });
            }}><p>Keep the existing bucket and prefix. Saving checks read access and resets the policy comparison baseline.</p>
              <button type="button" className="button outline-button compact" onClick={event => {
                const form = event.currentTarget.form;
                void perform(async () => {
                  const config = await api<unknown>(root + "monitors/" + monitor.id + "/config");
                  const field = form?.elements.namedItem("config");
                  if (field instanceof HTMLTextAreaElement) field.value = JSON.stringify(config, null, 2);
                });
              }}>Load current configuration</button>
              <label>Configuration JSON<textarea name="config" rows={10} required/></label>
              <button className="button outline-button compact">Validate and save</button>
            </form></details>}
            {monitor.enabled && admin && <button className="button outline-button compact" onClick={() => void perform(async () => {
              await api(root + "monitors/" + monitor.id, { method: "DELETE" }); await refresh(); })}>Disable</button>}
            {!monitor.enabled && admin && <button className="button outline-button compact" onClick={() => void perform(async () => {
              await api(root + "monitors/" + monitor.id + "/resume", jsonPost({}));
              setMessage("Monitor resumed. Its next attempt is scheduled immediately."); await refresh();
            })}>Resume</button>}
          </div>) : <p>No monitors scheduled.</p>}
          {monitorHistory && <section className="monitor-history" aria-live="polite">
            <div className="report-header"><h3>Recent evidence snapshots</h3>
              <button className="button outline-button compact" onClick={() => void perform(async () => {
                const packet = await api<Record<string, unknown>>(root + "monitors/" + monitorHistory.id + "/history/export?offset=" + monitorHistory.offset);
                const url = URL.createObjectURL(new Blob([JSON.stringify(packet, null, 2)], { type: "application/json" }));
                const link = document.createElement("a");
                link.href = url;
                link.download = `bergscope-drift-${monitorHistory.id}-${monitorHistory.offset}.json`;
                link.click();
                window.setTimeout(() => URL.revokeObjectURL(url), 0);
              })}><Download size={15}/> Download signed drift packet</button>
            </div>
            <p>Completed runs {monitorHistory.offset + 1}–{monitorHistory.offset + monitorHistory.rows.length}. Compare estimates only when scope and coverage match; a coverage gap is inconclusive.</p>
            {monitorHistory.rows.length ? <div className="dashboard-list">{monitorHistory.rows.map(snapshot => <article className="run-row monitor-snapshot" key={snapshot.id}>
              <span><strong>{snapshot.verdict || "Evidence recorded"}</strong><small>{new Date(snapshot.changed_at).toLocaleString()} · {snapshot.summary?.findings ?? 0} findings · {snapshot.summary?.objects ?? 0} objects / {snapshot.summary?.versions ?? 0} versions</small>
              <small>{snapshot.summary?.wastedBytes != null ? `${(snapshot.summary.wastedBytes / 1_000_000_000).toFixed(2)} GB observed as potentially recoverable` : "Storage estimate unavailable"} · {snapshot.summary?.unpricedBytes && snapshot.summary.unpricedBytes >= snapshot.summary.wastedBytes ? "Price unavailable for candidate storage classes" : snapshot.summary?.monthlyUsd != null ? `$${snapshot.summary.monthlyUsd}/month estimated` : "No price estimate"}{!!snapshot.summary?.unpricedBytes && snapshot.summary.unpricedBytes < snapshot.summary.wastedBytes && " · Partial pricing"}</small>
                {snapshot.comparison.status === "comparable" && <small>Change from the previous comparable run: {typeof snapshot.comparison.delta.wastedBytes === "number" ? `${snapshot.comparison.delta.wastedBytes > 0 ? "+" : snapshot.comparison.delta.wastedBytes < 0 ? "−" : ""}${(Math.abs(snapshot.comparison.delta.wastedBytes) / 1_000_000_000).toFixed(2)} GB candidate bytes` : "candidate-byte change unavailable"} · {typeof snapshot.comparison.delta.monthlyUsd === "string" ? signedMoney(snapshot.comparison.delta.monthlyUsd) : "cost change unavailable"} · {typeof snapshot.comparison.delta.findings === "number" ? `${snapshot.comparison.delta.findings > 0 ? "+" : snapshot.comparison.delta.findings < 0 ? "−" : ""}${Math.abs(snapshot.comparison.delta.findings)} findings` : "finding change unavailable"}</small>}
                {snapshot.comparison.status === "comparable" && snapshot.comparison.delta.findingChanges && <div className="monitor-drift-details">
                  <strong>Object-level change since previous comparable run</strong>
                  {snapshot.comparison.delta.findingChanges.status === "detail_limit" ? <small>Object-level comparison is skipped when either run contains more than 5,000 findings. Aggregate totals remain available.</small> : snapshot.comparison.delta.findingChanges.status === "unavailable" ? <small>Object-level details are unavailable for this snapshot. Aggregate totals remain available.</small> : <>
                    <small>{snapshot.comparison.delta.findingChanges.introducedCount} newly flagged · {snapshot.comparison.delta.findingChanges.noLongerFlaggedCount} no longer flagged · {snapshot.comparison.delta.findingChanges.changedCount} changed in observed attributes. “No longer flagged” does not mean deleted or recovered.</small>
                    {[...snapshot.comparison.delta.findingChanges.introduced.map(item => ({ label: "Newly flagged", item })),
                      ...snapshot.comparison.delta.findingChanges.noLongerFlagged.map(item => ({ label: "No longer flagged", item }))].map(({ label, item }) =>
                      <div className="monitor-drift-item" key={`${label}-${item.path}-${item.version}`}>
                        <span><b>{label}</b><code title={item.path}>{item.path}</code><small>Version {item.version} · {item.category.replaceAll("-", " ")}</small></span>
                        <small>{item.bytes.toLocaleString()} bytes</small>
                      </div>)}
                    {snapshot.comparison.delta.findingChanges.changed.map(change =>
                      <div className="monitor-drift-item" key={`changed-${change.after.path}-${change.after.version}`}>
                        <span><b>Observed attributes changed</b><code title={change.after.path}>{change.after.path}</code>
                          <small>Version {change.after.version} · {change.before.bytes.toLocaleString()} → {change.after.bytes.toLocaleString()} bytes</small></span>
                        <small>{change.after.category.replaceAll("-", " ")}</small>
                      </div>)}
                    {!snapshot.comparison.delta.findingChanges.introducedCount && !snapshot.comparison.delta.findingChanges.noLongerFlaggedCount && !snapshot.comparison.delta.findingChanges.changedCount && <small>No object-level finding changes were observed.</small>}
                  </>}
                </div>}
                {snapshot.comparison.status === "not_comparable" && <small className="history-warning">Trend suppressed because scope, scan settings, or evidence coverage changed.</small>}
                {snapshot.coverage_issues?.length > 0 && <small className="history-warning">Coverage gap: {snapshot.coverage_issues.join(" · ")}</small>}
                <small>Report fingerprint: <code>{snapshot.fingerprint}</code></small>
              </span>
            </article>)}</div> : <p>No completed monitor runs in this view.</p>}
            <div className="inline-actions">
              {monitorHistory.offset > 0 && <button className="button outline-button compact" onClick={() => void perform(async () => {
                const offset = Math.max(0, monitorHistory.offset - 50);
                const rows = await api<MonitorSnapshot[]>(root + "monitors/" + monitorHistory.id + "/history?offset=" + offset);
                setMonitorHistory({ ...monitorHistory, offset, rows });
              })}>Newer runs</button>}
              {monitorHistory.rows.length === 50 && <button className="button outline-button compact" onClick={() => void perform(async () => {
                const offset = monitorHistory.offset + 50;
                const rows = await api<MonitorSnapshot[]>(root + "monitors/" + monitorHistory.id + "/history?offset=" + offset);
                if (rows.length) setMonitorHistory({ ...monitorHistory, offset, rows });
                else setMessage("No older completed runs.");
              })}>Older runs</button>}
            </div>
          </section>}
           {monitors.some(monitor => monitor.scope_state !== "allowed") && <p className="inline-note">The Design Partner plan covers one agreed S3 bucket prefix. A monitor waits until that scope is confirmed and will not run outside it. <Link href="/contact">Contact Bergscope to review the scope</Link>.</p>}
        </div>
      </div></>}
    {tab === "alerts" && <>
      <div className="workspace-grid">
        <div className="surface incident-surface"><div className="incident-heading"><div><h2>Monitor incidents</h2><p>Repeated findings are grouped by monitor and type. The latest 100 incidents are shown.</p></div><span className="incident-total">{openAlerts ?? "—"} active</span></div>
          {visibleIncidents.length ? visibleIncidents.map(incident => <article className={`run-row incident-record incident-${incident.status}`} key={incident.id}>
            <div className="incident-copy"><span className="incident-status">{incident.status.replaceAll("_", " ")}</span>
              <strong>{incident.kind.replaceAll("_", " ")}</strong>
              {incident.status !== "resolved" && incidentGuidance[incident.kind] && <small>{incidentGuidance[incident.kind]}</small>}
              {incident.kind === "coverage" && incidentEvidence(incident.detail, "issues").length > 0 && <details>
                <summary>Review coverage gaps</summary>
                {incidentEvidence(incident.detail, "issues").map((issue, index) => <small key={index}>{issue}</small>)}
              </details>}
              {incident.kind === "missing_referenced_object" && incidentEvidence(incident.detail, "paths").length > 0 && <details>
                <summary>Review missing referenced paths</summary>
                {incidentEvidence(incident.detail, "paths").map(path => <small key={path}><code>{path}</code></small>)}
                <small>Up to 100 paths are shown. Open the source run for complete evidence.</small>
              </details>}
              {incident.kind === "deletion_retained" && typeof incident.detail?.targets === "number" &&
                <small>{incident.detail.targets} requested targets in the source run. Review each verdict before taking action.</small>}
              {incident.kind === "storage_leak" && incident.detail && <details>
                <summary>Review storage estimate</summary>
                {typeof incident.detail.wastedBytes === "number" &&
                  <small>{incident.detail.wastedBytes.toLocaleString()} candidate bytes observed</small>}
                {typeof incident.detail.unpricedBytes === "number" && incident.detail.unpricedBytes > 0 &&
                  <small>{incident.detail.unpricedBytes.toLocaleString()} candidate bytes have no configured rate.</small>}
                <small>Open the source run to inspect object versions and estimate assumptions before considering cleanup.</small>
              </details>}
              {incident.kind === "policy_drift" && incident.detail && <details>
                <summary>Review observed policy changes</summary>
                {policyChangeDetails(incident.detail).map((change, index) => <small key={index}>
                  <code>{change.table}</code> · {change.field} · {policyValue(change.before)} → {policyValue(change.after)}
                </small>)}
                {typeof incident.detail?.changeCount === "number" && incident.detail.changeCount > 100 &&
                  <small>Showing the first 100 of {incident.detail.changeCount} changes. Open the source run for full evidence.</small>}
                {([['newlyObserved', 'Newly observed'], ['noLongerObserved', 'No longer observed']] as const).map(([key, label]) =>
                  Array.isArray(incident.detail?.[key]) && (incident.detail[key] as unknown[]).filter((item): item is string => typeof item === "string")
                    .map(table => <small key={key + table}>{label} · <code>{table}</code></small>))}
                <small>Observation changes do not establish that a table was created or deleted.</small>
              </details>}
              <small>Seen {incident.occurrence_count} {incident.occurrence_count === 1 ? "time" : "times"} · First {new Date(incident.first_seen_at).toLocaleString()} · Last {new Date(incident.last_seen_at).toLocaleString()}</small>
              <small>Owner: {incident.assigned_to_email || "Unassigned"}</small>
              {admin && incident.status !== "resolved" && <label>Assign incident
                <select value={incident.assigned_to ?? ""} onChange={event => {
                  const assignee = event.target.value || null;
                  void perform(async () => {
                    await api(root + "alert-incidents/" + incident.id + "/assignment", jsonPost({ assignee }));
                    setOlderIncidents(previous => previous.map(item => item.id === incident.id
                      ? { ...item, assigned_to: assignee, assigned_to_email: team.find(member => member.id === assignee)?.email ?? null } : item));
                    await refresh();
                  });
                }}><option value="">Unassigned</option>{team.map(member =>
                  <option key={member.id} value={member.id}>{member.email}</option>)}</select>
              </label>}
              <IncidentAssignmentHistory root={root} id={incident.id}/>
              <IncidentObservationHistory root={root} id={incident.id} openRun={run => { navigate("runs"); selectRun(run); }}/>
              {incident.status === "acknowledged" && <small>Acknowledged by {incident.acknowledged_by_email || "a former member"} · {incident.acknowledged_at ? new Date(incident.acknowledged_at).toLocaleString() : ""}</small>}
              {incident.resolved_at && <small>Resolved {new Date(incident.resolved_at).toLocaleString()}</small>}
            </div>
            <button className="alert-open" onClick={() => { navigate("runs"); selectRun(incident.latest_run_id); }} aria-label={`Open latest ${incident.kind.replaceAll("_", " ")} run`}><ArrowRight size={15}/></button>
            {admin && incident.status === "open" && <button className="button outline-button compact" onClick={() => void perform(async () => {
              await api(root + "alert-incidents/" + incident.id + "/acknowledge", jsonPost({}));
              setOlderIncidents(previous => previous.map(item => item.id === incident.id ? {...item, status: "acknowledged"} : item));
              await refresh();
            })}>Acknowledge</button>}
          </article>) : <p>No monitor incidents yet. New recurring findings will be grouped here without hiding their run history.</p>}
          {incidents.length === 100 && moreIncidents && <button className="button outline-button compact" onClick={() => void perform(async () => {
            const page = await api<AlertIncident[]>(root + `alert-incidents?offset=${incidentOffset}`);
            setOlderIncidents(previous => [...previous, ...page]);
            setIncidentOffset(previous => previous + page.length);
            setMoreIncidents(page.length === 100);
          })}>Load older incidents</button>}
          {alerts.length > 0 && <details className="incident-history"><summary>Per-run alert history ({alerts.length})</summary>
            {alerts.map(alert => <button className="alert-history-item" key={alert.run_id + alert.kind} onClick={() => { navigate("runs"); selectRun(alert.run_id); }}>
              <span>{alert.kind.replaceAll("_", " ")}</span><small>{new Date(alert.created_at).toLocaleString()}</small><ArrowRight size={14}/>
            </button>)}
          </details>}
        </div>
      </div>
    </>}
    <div className="workspace-grid">
    {tab === "settings" && <>
      {admin && <SharedFeedback key={root} root={root} openRun={id => { navigate("runs"); selectRun(id); }}/>}
      <div className="surface"><h2>Alert notifications</h2>
        <p>Get an email when a scheduled monitor records an alert. Emails include the alert type and workspace link, never object paths or source metadata.</p>
        {!notificationPreference && <p role="status">{refreshIssues.includes("notification-preferences")
          ? "Notification preferences could not be loaded."
          : "Loading notification preferences…"}</p>}
        {!notificationPreference && refreshIssues.includes("notification-preferences") &&
          <button className="button outline-button compact" onClick={() => void perform(refresh)}>Retry preferences</button>}
        {notificationPreference && <label className="check"><input type="checkbox" checked={notificationPreference.email_alerts}
          disabled={!notificationPreference.email_configured}
          onChange={event => { const emailAlerts = event.currentTarget.checked; void perform(async () => {
            const updated = await api<Pick<NotificationPreference, "email_alerts">>(root + "notification-preferences", {
              method: "PUT", headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ email_alerts: emailAlerts }),
            });
            setNotificationPreference({ ...notificationPreference, ...updated });
            setMessage(updated.email_alerts ? "Alert emails enabled." : "Alert emails disabled.");
          }); }}/>
          Email alerts for my account</label>}
        {notificationPreference && !notificationPreference.email_configured && <p className="inline-note" role="status">Email delivery is unavailable until the service email provider is configured.</p>}
        {notificationPreference?.email_configured && <p className="muted">Email alerts are off by default and sent only to members who opt in.</p>}
      </div>
      {admin && <div className="surface"><h2>Alert delivery history</h2>
        <p>Provider acceptance does not confirm inbox delivery. Failed deliveries can be retried while the recipient remains opted in.</p>
        {alertDeliveries.length ? <div className="dashboard-list">{[...alertDeliveries, ...olderDeliveries.filter(d => !alertDeliveries.some(a => a.id === d.id))].map(delivery => <article className="run-row" key={delivery.id}>
          <span>{delivery.kind.replaceAll("_", " ")}<small>{delivery.status === "sent" ? `Accepted by email provider · ${delivery.sent_at ? new Date(delivery.sent_at).toLocaleString() : ""}`
            : delivery.status === "failed" ? `Failed after ${delivery.attempt_count} attempt${delivery.attempt_count === 1 ? "" : "s"}`
              : delivery.status === "cancelled" ? "Cancelled after the member disabled email alerts"
              : `${delivery.status} · attempt ${delivery.attempt_count}`}</small>
            {delivery.last_error && <small>{delivery.last_error}</small>}</span>
          {delivery.status === "failed" && <button className="button outline-button compact" onClick={() => void perform(async () => {
            await api(root + "alert-deliveries/" + delivery.id + "/retry", jsonPost({})); await refresh();
            setOlderDeliveries([]); setDeliveryOffset(0); setDeliveryMore(true);
          })}>Retry delivery</button>}
        </article>)}</div> : <p>No alert emails have been queued. Enable email alerts to receive future monitor notifications.</p>}
        {alertDeliveries.length === 50 && deliveryMore && <button className="button outline-button compact" onClick={() => void perform(async () => {
          const offset = deliveryOffset + 50;
          const page = await api<AlertDelivery[]>(root + "alert-deliveries?offset=" + offset);
          setOlderDeliveries(previous => [...previous, ...page]); setDeliveryOffset(offset); setDeliveryMore(page.length === 50);
        })}>Load older deliveries</button>}
      </div>}
    </>}
    {tab === "team" && <>
      <div className="surface"><h2>Team</h2>{team.map(member => <div className="run-row" key={member.id}>{member.email}<strong>{member.role}</strong>
        {owner && member.role !== "owner" && <button className="button outline-button compact" onClick={() => void perform(async () => {
          await api(root + "members/" + member.id, { method: "DELETE" }); await refresh(); })}>Remove</button>}</div>)}
        {owner && <form className="form-stack" onSubmit={event => {
          event.preventDefault(); const data = new FormData(event.currentTarget);
          void perform(async () => { const created = await api<{ invitation: string }>(root + "members",
            jsonPost({ email: value(data, "email"), role: value(data, "role") })); setInvitation(created.invitation); await refresh(); });
        }}><label>Teammate email<input name="email" type="email" required/></label>
          <label>Role<select name="role"><option value="member">Member</option><option value="admin">Admin</option></select></label>
          <button className="button outline-button compact">Create invitation</button></form>}
        {invitation && <div><p>Share this private, single-use link with the intended teammate. They must sign in with the invited email.</p>
          <button className="button outline-button compact" type="button" onClick={() => void perform(async () => {
            await navigator.clipboard.writeText(`${window.location.origin}/workspace#invite=${encodeURIComponent(invitation)}`);
          })}>Copy invitation link</button><p className="wrap"><code>{invitation}</code></p></div>}
        {owner && <section><h3>Pending invitations</h3>
          {pendingInvitations.length ? pendingInvitations.map(invite => <div className="run-row" key={invite.recipient}>
            <span>{invite.recipient} · {invite.role}<small>Expires {new Date(invite.expires_at).toLocaleString()}</small></span>
            <button className="button outline-button compact" onClick={() => void perform(async () => {
              await api(root + "invitations", { ...jsonPost({ email: invite.recipient }), method: "DELETE" });
              setInvitation(""); await refresh(); setMessage("Invitation revoked.");
            })}>Revoke</button>
          </div>) : <p>No pending invitations.</p>}
        </section>}
      </div>
    </>}
      {tab === "keys" && admin && <div className="surface"><h2>API keys</h2>
        <p>Use a dedicated key for each integration. New keys start with report access only; grant only the permissions that job needs.</p>
        {tokens.map(token => <div className="run-row" key={token.id}><span>{token.label}<small className="muted">{token.scopes.join(" · ")}<br/>Expires {token.expires_at ? new Date(token.expires_at).toLocaleDateString() : "never (legacy key)"} · Last used {token.last_used_at ? new Date(token.last_used_at).toLocaleString() : "never"} · {token.request_count.toLocaleString()} requests</small></span><button className="button outline-button compact"
          onClick={() => void perform(async () => { await api(root + "keys/" + token.id, { method: "DELETE" }); await refresh(); })}>Revoke</button></div>)}
        <form className="form-stack" onSubmit={event => {
          event.preventDefault(); const data = new FormData(event.currentTarget);
          void perform(async () => { const key = await api<{ token: string }>(root + "keys", jsonPost({ name: value(data, "label"), expires_in_days: Number(value(data, "expires")), scopes: data.getAll("scope").map(String) }));
            setCreatedKey(key.token); await refresh(); });
        }}><label>Key label<input name="label" minLength={2} required/></label><fieldset className="key-scopes"><legend>Permissions</legend>
          <label className="check"><input type="checkbox" name="scope" value="scans:read" defaultChecked/> Read scan results, reports, and report exports</label>
          <label className="check"><input type="checkbox" name="scope" value="scans:create"/> Upload a metadata bundle to start a scan</label>
          <label className="check"><input type="checkbox" name="scope" value="bundles:read"/> Download original uploaded metadata bundles</label>
          <label className="check"><input type="checkbox" name="scope" value="monitors:read"/> Read monitor configuration and history</label>
          <label className="check"><input type="checkbox" name="scope" value="alerts:read"/> Read workspace alerts</label>
          <label className="check"><input type="checkbox" name="scope" value="reviews:read"/> Read review decisions and evidence packets</label>
        </fieldset><label>Expires after<select name="expires" defaultValue="90"><option value="30">30 days</option><option value="90">90 days</option><option value="365">365 days</option></select></label><button className="button outline-button compact">Create key</button></form>
        {createdKey && <p>Copy this key now; it is shown once. <code className="wrap">{createdKey}</code></p>}
      </div>}
        {tab === "billing" && owner && billing && <div className="surface"><h2>Subscription</h2>
          {billing.checkoutPending && !billing.paidAccess && <div className="inline-note" role="status">
            <p>A checkout for {billing.checkoutPending.plan.replaceAll("_", " ")} is in progress with {billing.checkoutPending.provider}.
              {" "}The reservation expires at {new Date(billing.checkoutPending.expires_at).toLocaleString()}.
              Paid access starts after the provider confirms the subscription.</p>
            {billing.providers.includes(billing.checkoutPending.provider) && <button type="button"
              className="button solid compact" onClick={() => {
                const pending = billing.checkoutPending;
                if (pending) void perform(async () => {
                  const result = await api<{ url: string }>(root + "billing/checkout",
                    jsonPost({ provider: pending.provider, plan: pending.plan }));
                  window.location.assign(result.url);
                });
              }}>Resume checkout</button>}
            <button type="button" className="button outline-button compact" onClick={() => void perform(refresh)}>Refresh billing status</button>
          </div>}
          {billingReturn === "cancel" && <p className="inline-note" role="status">You returned from checkout without a success confirmation. Your current subscription state is shown below.</p>}
          {billingReturn === "return" && <div className="inline-note" role="status"><p>{billingReturnStatus === "confirmed"
            ? "Subscription confirmed by the billing provider. Your workspace plan and limits are shown below."
            : billingReturnStatus === "not_confirmed"
              ? "We haven’t received a confirmed subscription update yet. No paid access is shown until the provider’s signed event is processed. Refresh this page in a moment or contact support if you completed checkout."
              : "Checkout returned. Waiting for the billing provider’s signed subscription update; paid access will appear here after it is verified."}</p>
            {billingReturnStatus === "not_confirmed" && <button type="button" className="button outline-button compact" onClick={() => {
              setBillingReturnStatus("checking");
              void api<Billing>(root + "billing").then(latest => {
                setBilling(latest); setBillingReturnStatus(latest.paidAccess ? "confirmed" : "not_confirmed");
              }).catch(() => setBillingReturnStatus("not_confirmed"));
            }}>Check subscription status</button>}
          </div>}
          <p>{billing.account ? billing.account.plan + " · " + billing.account.status : "Explorer allowance"} · {billing.tableLimit} Iceberg tables/capture · {billing.monitorLimit} scheduled monitors</p>
          <div className="billing-usage">
            <div><strong>{billing.usedRuns.toLocaleString()} of {billing.runLimit.toLocaleString()} runs used</strong>
              <span>{billing.resetsAt ? `Resets ${new Date(billing.resetsAt).toLocaleString(undefined, { timeZone: "UTC", timeZoneName: "short" })}` : "This calendar month"} · deleted evidence does not restore allowance</span></div>
            <div className="billing-usage-track" role="progressbar" aria-label="Monthly evidence run allowance" aria-valuemin={0} aria-valuemax={billing.runLimit} aria-valuenow={Math.min(billing.usedRuns, billing.runLimit)}>
              <span style={{ width: `${Math.min(100, billing.runLimit ? billing.usedRuns / billing.runLimit * 100 : 0)}%` }} />
            </div>
          </div>
          {billing.account?.status === "past_due" && <p className="inline-note">Payment is overdue. {billing.paidAccess && billing.account.past_due_ends_at
            ? `Your paid limits remain available until ${new Date(billing.account.past_due_ends_at).toLocaleString()}.`
            : "Your paid access is currently unavailable. Review your billing details in the provider portal."}</p>}
          {billing.account?.plan === "design_partner" && ["active", "trialing", "on_trial", "trial", "past_due"].includes(billing.account.status) && <p className="inline-note">Design Partner scope: {billing.scope ? <code>s3://{billing.scope.bucket}/{billing.scope.prefix}</code> : "Not confirmed yet. The first scan or monitor configuration locks one prefix after it is agreed."}</p>}
        <details><summary>Billing details for workpapers</summary>
          <form className="form-stack" onSubmit={event => {
            event.preventDefault(); const data = new FormData(event.currentTarget);
            void perform(async () => {
              await api(root + "billing/profile", jsonPost({ buyer_name: value(data, "buyer"),
                country: value(data, "country").toUpperCase(), tax_id: value(data, "tax") || null }));
              setMessage("Billing details saved."); await refresh();
            });
          }}><label>Legal buyer name<input name="buyer" defaultValue={billing.profile?.buyer_name ?? ""} required/></label>
            <label>Two-letter country code<input name="country" defaultValue={billing.profile?.country ?? ""} pattern="[A-Za-z]{2}" required/></label>
            <label>Tax ID or GSTIN<input name="tax" defaultValue={billing.profile?.tax_id ?? ""} maxLength={40}/></label>
            <button className="button outline-button compact">Save billing details</button>
          </form>
        </details>
        {billing.account && ["active", "trialing", "on_trial", "trial", "past_due"].includes(billing.account.status) ?
          <p className="inline-note">Manage your existing subscription through the billing portal.</p> : billing.providers.length ? <form className="form-stack" onSubmit={event => {
          event.preventDefault(); const data = new FormData(event.currentTarget);
          void perform(async () => { const result = await api<{ url: string }>(root + "billing/checkout",
            jsonPost({ provider: value(data, "provider"), plan: value(data, "plan") }));
            trackAnalyticsEvent("checkout_started", { provider: value(data, "provider"), plan: value(data, "plan"), transport_type: "beacon" });
            window.location.assign(result.url); });
        }}><label>Billing provider<select name="provider" defaultValue={billing.checkoutPending?.provider}>{billing.providers.map(provider => <option key={provider}>{provider}</option>)}</select></label>
          <label>Plan<select name="plan" defaultValue={billing.checkoutPending?.plan ?? initialPlan ?? "design_partner"}><option value="design_partner">Design Partner</option><option value="platform">Platform</option><option value="enterprise">Enterprise</option></select></label>
          <button className="button solid compact">Open hosted checkout</button></form> : <p className="inline-note">Online checkout is temporarily unavailable while billing activation is being finalized. <Link href="/contact">Contact Bergscope</Link> and we’ll help you choose a plan.</p>}
        {billing.account?.provider && ["stripe", "dodo"].includes(billing.account.provider) && <button className="button outline-button compact" onClick={() =>
          void perform(async () => { const result = await api<{ url: string }>(root + "billing/portal", jsonPost({})); window.location.assign(result.url); })}>Open billing portal</button>}
        <InvoiceHistory key={root} root={root} initial={billing.invoices} initialMore={billing.invoicesHaveMore}/>
      </div>}
      {tab === "settings" && analytics && <div className="surface"><h2>Onboarding &amp; usage</h2>
        <ul><li>Workspace created</li><li>{analytics.firstNonSyntheticRunSeconds == null ? "Pending: complete a non-synthetic analysis" : "First non-synthetic analysis completed"}</li>
          <li>{monitors.some(item => item.enabled) ? "Monitor active" : "Optional: schedule a read-only monitor"}</li></ul>
        <p>First non-synthetic run: {analytics.firstNonSyntheticRunSeconds == null ? "Pending or not recorded" : Math.round(analytics.firstNonSyntheticRunSeconds / 60) + " min"}</p>
        <p>First non-synthetic coverage-complete run: {analytics.firstNonSyntheticCompleteSeconds == null ? "Pending or not recorded" : Math.round(analytics.firstNonSyntheticCompleteSeconds / 60) + " min"}</p>
        <small>These milestones use retained reports and exclude the built-in synthetic sandbox. Offline bundle contents are supplied by the uploader.</small>
        {analytics.retainedRunsBySource && <section><h3>Evidence sources</h3>
          {analytics.retainedRunsBySource.length ? analytics.retainedRunsBySource.map(source => <p key={source.kind}>
            {source.kind === "synthetic" ? "Synthetic practice" : source.kind === "offline" ? "Offline bundles" : source.kind === "monitor" ? "Scheduled monitor captures" : "Live cloud captures"} · {source.completed} completed · {source.coverage_complete} coverage-complete
          </p>) : <p>No retained completed runs.</p>}
          <small>Counts reflect retained reports. Coverage completeness is limited to the declared scope.</small>
        </section>}
        <p>{analytics.retention90Days.active_days} active days · {analytics.retention90Days.active_weeks} active weeks in the past 90 days</p>
        {analytics.events.map(event => <div className="run-row" key={event.name}>{event.name.replaceAll("_", " ")} <strong>{event.count}</strong></div>)}
      </div>}
    </div>
  </Dashboard>;
}
function InvoiceHistory({ root, initial, initialMore }: {
  root: string; initial: Billing["invoices"]; initialMore: boolean;
}) {
  const [extra, setExtra] = useState<Billing["invoices"]>([]);
  const [more, setMore] = useState(initialMore);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function load() {
    setBusy(true); setError("");
    try {
      const page = await api<{ invoices: Billing["invoices"]; haveMore: boolean }>(
        root + "billing/invoices?offset=" + (initial.length + extra.length));
      setExtra(previous => [...previous, ...page.invoices]); setMore(page.haveMore);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not load invoices."); }
    finally { setBusy(false); }
  }
  return <section><h3>Invoice workpapers</h3>
    {!initial.length && <p>No paid invoices recorded yet.</p>}
    {[...initial, ...extra].map(invoice => <a className="run-row" key={invoice.provider + invoice.provider_invoice}
      href={"/api/" + root + "billing/invoices/" + invoice.provider + "/" + encodeURIComponent(invoice.provider_invoice)}>
      <span>{invoice.provider_invoice}<small>{new Date(invoice.paid_at).toLocaleDateString()} · {invoice.currency}</small></span>
      <strong>PDF workpaper</strong></a>)}
    {error && <p role="alert">{error}</p>}
    {more && <button type="button" className="button outline-button compact" disabled={busy} onClick={() => void load()}>
      {busy ? "Loading…" : "Load older invoices"}</button>}
  </section>;
}
type IncidentObservation = {run_id: string; kind: string; created_at: string; fingerprint: string | null};
function IncidentObservationHistory({root, id, openRun}: {root: string; id: string; openRun: (id: string) => void}) {
  const [rows, setRows] = useState<IncidentObservation[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [more, setMore] = useState(false);
  async function load(offset: number) {
    setBusy(true); setError("");
    try {
      const page = await api<IncidentObservation[]>(root + "alert-incidents/" + id + "/events?offset=" + offset);
      setRows(previous => offset ? [...(previous ?? []), ...page.slice(0, 50)] : page.slice(0, 50));
      setMore(page.length > 50);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Observations unavailable."); }
    finally { setBusy(false); }
  }
  return <details onToggle={event => { if (event.currentTarget.open && rows === null && !busy) void load(0); }}>
    <summary>Source observation history</summary>
    {busy && <small>Loading observations…</small>}
    {error && <><small role="alert">{error}</small><button type="button" className="button outline-button compact"
      onClick={() => void load(rows?.length ?? 0)}>Retry</button></>}
    {rows?.length === 0 && <small>No retained observations.</small>}
    {rows?.map(row => <div key={row.run_id}><small>{new Date(row.created_at).toLocaleString()} ·
      {" "}{row.fingerprint ? row.fingerprint.slice(0, 12) : "Fingerprint unavailable"}</small>
      <button type="button" className="button outline-button compact" onClick={() => openRun(row.run_id)}>Open source run</button></div>)}
    {more && <button type="button" className="button outline-button compact" disabled={busy}
      onClick={() => void load(rows?.length ?? 0)}>Load older observations</button>}
  </details>;
}

function IncidentAssignmentHistory({ root, id }: { root: string; id: string }) {
  const [rows, setRows] = useState<{ created_at: string; actor_email: string | null; assignee_email: string | null }[] | null>(null);
  const [error, setError] = useState("");
  return <details onToggle={event => {
    if (!event.currentTarget.open) return;
    setError(""); setRows(null);
    void api<NonNullable<typeof rows>>(root + "alert-incidents/" + id + "/assignments")
      .then(setRows).catch((reason: Error) => setError(reason.message));
  }}><summary>Assignment history</summary>
    {error ? <small role="alert">{error}</small> : rows === null ? <small>Loading assignments…</small> :
      rows.length ? rows.map((row, index) => <small key={index}>
        {new Date(row.created_at).toLocaleString()} · {row.actor_email || "Former member"} → {row.assignee_email || "Unassigned"}
      </small>) : <small>No assignment changes recorded.</small>}
  </details>;
}

function ReportReview({ root, runId, report, admin, team }: {
  root: string; runId: string; report: Report; admin: boolean; team: TeamMember[];
}) {
  const [review, setReview] = useState<ReviewBundle>();
  const [note, setNote] = useState("");
  const [assignee, setAssignee] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const endpoint = root + "scans/" + runId + "/reviews";

  const load = useCallback(async () => {
    const data = await api<ReviewBundle>(endpoint);
    setReview(data);
    if (data.case?.assigned_to) setAssignee(data.case.assigned_to);
  }, [endpoint]);

  useEffect(() => {
    let active = true;
    api<ReviewBundle>(endpoint).then(data => {
      if (!active) return;
      setReview(data);
      if (data.case?.assigned_to) setAssignee(data.case.assigned_to);
    }).catch((reason: Error) => {
      if (active) setError(reason.message);
    });
    return () => { active = false; };
  }, [endpoint]);

  async function act(action: string, assignedTo?: string) {
    setBusy(true); setError(""); setMessage("");
    try {
      await api(endpoint, jsonPost({ action, assigned_to: assignedTo || null, note: note.trim(),
        expected_updated_at: action === "open" ? null : review?.case?.updated_at }));
      await load(); setNote(""); setMessage("Review record updated.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Review update failed.");
    } finally { setBusy(false); }
  }

  const reviewOpen = review?.case?.status === "pending" || review?.case?.status === "more_evidence";
  return <section className="review-panel" aria-labelledby="governed-review-heading">
    <div><p className="eyebrow">GOVERNED REVIEW</p><h3 id="governed-review-heading">Record a decision against this report</h3>
      <p>Review decisions are linked to the signed report fingerprint. They do not change the scan or modify customer storage.</p>
      <p className="review-fingerprint">Report fingerprint: <code>{report.fingerprint}</code></p>
      <a className="button outline-button compact" href="/contact?topic=Workspace%20or%20billing%20support&amp;context=evidence-review">Get help with this review</a>
    </div>
    {error && <p className="errors" role="alert">{error}</p>}
    {message && <p className="inline-note" role="status">{message}</p>}
    {!review && <p>Loading review history…</p>}
    {review?.case === null && (admin ? <div className="review-controls">
      <label>Assign reviewer (optional)<select value={assignee} onChange={event => setAssignee(event.target.value)}>
        <option value="">Leave unassigned</option>{team.map(member => <option key={member.id} value={member.id}>{member.email} · {member.role}</option>)}
      </select></label>
      <label>Opening note (optional)<textarea value={note} onChange={event => setNote(event.target.value)} maxLength={2000}/></label>
      <button className="button solid compact" disabled={busy} onClick={() => void act("open", assignee)}>Open review case</button>
    </div> : <p>No review case has been opened for this report.</p>)}
    {review?.case && <>
      <div className="review-case-summary"><strong>{review.case.status.replaceAll("_", " ")}</strong>
        <span>{review.case.assigned_to_email ? `Assigned to ${review.case.assigned_to_email}` : "No reviewer assigned"}</span>
        <small>Opened by {review.case.opened_by_email || "a former member"} · updated {new Date(review.case.updated_at).toLocaleString()}</small>
      </div>
      <a className="button outline-button compact" href={"/api/" + endpoint + "/export"}>Download report and review packet</a>
      <button className="button outline-button compact" disabled={busy} onClick={() => {
        setError(""); void load().catch((reason: Error) => setError(reason.message));
      }}>Refresh review history</button>
      {review.can_assign && reviewOpen && <div className="review-controls review-assignment">
        <label>Reviewer<select value={assignee} onChange={event => setAssignee(event.target.value)}>
          <option value="">Select a reviewer</option>{team.map(member => <option key={member.id} value={member.id}>{member.email} · {member.role}</option>)}
        </select></label>
        <button className="button outline-button compact" disabled={busy || !assignee} onClick={() => void act("assign", assignee)}>Assign reviewer</button>
      </div>}
      {review.can_decide && reviewOpen && <div className="review-controls">
        <label>Decision note<textarea value={note} onChange={event => setNote(event.target.value)} maxLength={2000}
          placeholder="Explain the evidence reviewed or the gap to resolve."/></label>
        <div className="inline-actions">
          <button className="button solid compact" disabled={busy} onClick={() => void act("approve")}>Approve evidence review</button>
          <button className="button outline-button compact" disabled={busy || note.trim().length < 5} onClick={() => void act("request_evidence")}>Request more evidence</button>
          <button className="button outline-button compact" disabled={busy || note.trim().length < 5} onClick={() => void act("reject")}>Reject with reason</button>
        </div>
      </div>}
      {review.can_assign && !reviewOpen && <button className="button outline-button compact" disabled={busy}
        onClick={() => void act("reopen")}>Reopen review case</button>}
      <ol className="review-timeline">{review.events.map(event => <li key={event.id}>
        <strong>{event.event_type.replaceAll("_", " ")}</strong><small>{event.actor_email || "Former member"} · {new Date(event.created_at).toLocaleString()}</small>
        {event.assigned_to_email && <small>Reviewer: {event.assigned_to_email}</small>}
        {event.note && <p>{event.note}</p>}
      </li>)}</ol>
    </>}
  </section>;
}
