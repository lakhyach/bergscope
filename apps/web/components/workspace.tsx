"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { Activity, ArrowRight, BookOpenCheck, Cloud, Github, KeyRound, Layers3, LogOut, ShieldCheck, Upload } from "lucide-react";
import { api, jsonPost, Report } from "@/lib/report";
import { trackAnalyticsEvent } from "@/lib/analytics";
import { ReportView } from "./sandbox";

type Membership = { id: string; name: string; role: "owner" | "admin" | "member" };
type Person = { email: string; workspaces: Membership[] };
type Run = { id: string; status: string; kind: string; created_at: string; error?: string };
type RunResult = { status: string; report: Report | null; error?: string };
type Notice = { run_id: string; kind: string; detail: Record<string, unknown> };
type Monitor = { id: string; name: string; schedule_hours: number; enabled: boolean;
  scope_state: "allowed" | "needs_confirmation" | "outside_scope" };
type TeamMember = { id: string; email: string; role: string };
type Token = { id: string; label: string; created_at: string; expires_at: string | null; last_used_at: string | null };
type Billing = { account: { plan: string; status: string; provider: string } | null; runLimit: number;
  tableLimit: number; monitorLimit: number;
  scope: { bucket: string; prefix: string; bound_at: string } | null;
  profile: { buyer_name: string; country: string; tax_id: string | null } | null;
  providers: string[]; invoices: { provider: string; provider_invoice: string; currency: string; minor_amount: number }[] };
type Analytics = { events: { name: string; count: number }[]; timeToValueSeconds: number | null;
  retention90Days: { active_days: number; active_weeks: number } };

const value = (form: FormData, key: string) => String(form.get(key) ?? "").trim();
const lines = (form: FormData, key: string) => value(form, key).split(/\r?\n/).filter(Boolean);

type PlanId = "design_partner" | "platform" | "enterprise";
const planNames: Record<PlanId, string> = { design_partner: "Design Partner", platform: "Platform", enterprise: "Enterprise" };

function Login({ reload, initialSignup = false, initialPlan }: { reload: () => Promise<void>; initialSignup?: boolean; initialPlan?: PlanId }) {
  const [signup, setSignup] = useState(initialSignup);
  const [github, setGithub] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { void api<{ github: boolean }>("auth/providers").then(result => setGithub(result.github)).catch(() => {}); }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const credentials = { email: value(data, "email"), password: String(data.get("password") ?? "") };
      await api("auth/" + (signup ? "signup" : "login"), jsonPost(signup ?
        { ...credentials, workspace: value(data, "workspace"), website: value(data, "website"), legal_acceptance: data.get("legal_acceptance") === "on" } : credentials));
      if (signup) trackAnalyticsEvent("workspace_signup_completed");
      await reload();
    } catch (error) { setError(error instanceof Error ? error.message : "Unable to sign in."); }
    finally { setBusy(false); }
  }

  return <div className="entry-grid">
    <div className="entry-visual"><div className="entry-visual-content"><p className="eyebrow"><span className="status-dot"/> PRIVATE WORKSPACE</p><h1>{signup ? "Bring your Iceberg evidence into focus." : "Review the lake."}</h1>
      <p className="page-intro">Upload a metadata-only bundle, connect read-only monitoring, and keep your evidence in one place.</p><div className="entry-visual-diagram"><span>ICEBERG METADATA</span><i/><span>OBSERVED OBJECTS</span><i/><span>SIGNED WORKPAPER</span></div><small><ShieldCheck size={14}/> Scoped inspection · replayable results</small></div></div>
    <form className="surface form-stack" onSubmit={submit}>
      <h2>{signup ? "Create an account" : "Sign in"}</h2>
      {signup && initialPlan && <p className="inline-note">Selected plan: <strong>{planNames[initialPlan]}</strong>. You can review the plan and checkout total before confirming payment.</p>}
      {signup && <label>Workspace name<input name="workspace" minLength={2} maxLength={100} required/></label>}
      <label>Email<input name="email" type="email" autoComplete="email" required/></label>
      <label>Password<input name="password" type="password" minLength={12} maxLength={128}
        autoComplete={signup ? "new-password" : "current-password"} required/></label>
      {signup && <label className="honey" aria-hidden="true">Website<input name="website" tabIndex={-1} autoComplete="off"/></label>}
      {signup && <label className="check legal-acceptance"><input name="legal_acceptance" type="checkbox" required/> <span>I agree to the <Link href="/terms" target="_blank">Terms</Link> and acknowledge the <Link href="/privacy" target="_blank">Privacy notice</Link>.</span></label>}
      <button className="button solid" disabled={busy}>{signup ? "Create workspace" : "Sign in"} <ArrowRight size={17}/></button>
      {github && <button type="button" className="button outline-button" onClick={() => {
        const acceptance = signup ? document.querySelector<HTMLInputElement>('input[name="legal_acceptance"]') : null;
        if (signup && !acceptance?.checked) {
          acceptance?.reportValidity();
          return;
        }
        const oauthUrl = new URL("/api/auth/github", window.location.origin);
        if (signup) {
          oauthUrl.searchParams.set("signup", "true");
          oauthUrl.searchParams.set("legal_acceptance", "true");
        }
        window.location.assign(oauthUrl.href);
      }}><Github size={17} aria-hidden="true"/> Continue with GitHub</button>}
      <button className="button plain compact" type="button" onClick={() => { setSignup(!signup); setError(""); }}>
        {signup ? "Already have an account? Sign in" : "Create a workspace"}</button>
      {error && <p className="errors" role="alert">{error}</p>}
    </form>
  </div>;
}

export function Workspace({ initialSignup = false, initialPlan }: { initialSignup?: boolean; initialPlan?: PlanId }) {
  const [user, setUser] = useState<Person | null | undefined>(undefined);
  const reload = useCallback(async () => {
    try { setUser(await api<Person>("auth/me")); }
    catch { setUser(null); }
  }, []);
  useEffect(() => {
    let active = true;
    void api<Person>("auth/me").then(person => { if (active) setUser(person); }, () => { if (active) setUser(null); });
    return () => { active = false; };
  }, []);
  if (user === undefined) return <p role="status">Loading workspace…</p>;
  if (!user) return <Login reload={reload} initialSignup={initialSignup} initialPlan={initialPlan}/>;
  return <Account user={user} reload={reload} initialPlan={initialPlan}/>;
}

function Account({ user, reload, initialPlan }: { user: Person; reload: () => Promise<void>; initialPlan?: PlanId }) {
  const [workspace, setWorkspace] = useState(user.workspaces[0]?.id ?? "");
  const [inviteError, setInviteError] = useState("");
  const current = user.workspaces.find(item => item.id === workspace) ?? user.workspaces[0];
  return <>
    <div className="workspace-top">
      <div><p className="eyebrow">PRIVATE WORKSPACE</p><h1>{current?.name ?? "Workspace"}</h1></div>
      <div className="workspace-switch">
        <label>Workspace<select value={current?.id ?? ""} onChange={event => setWorkspace(event.target.value)}>
          {user.workspaces.map(item => <option key={item.id} value={item.id}>{item.name} · {item.role}</option>)}
        </select></label>
        <button className="button outline-button compact" onClick={async () => { await api("auth/logout", jsonPost({})); await reload(); }}>
          <LogOut size={16}/> Sign out</button>
      </div>
    </div>
    <details className="surface invite-panel"><summary>Accept a workspace invitation</summary>
      <form className="form-stack" onSubmit={event => {
        event.preventDefault(); const data = new FormData(event.currentTarget);
        setInviteError("");
        void api<{ workspace: string }>("invitations/accept", jsonPost({ token: value(data, "token") }))
          .then(async accepted => { await reload(); setWorkspace(accepted.workspace); })
          .catch((error: Error) => setInviteError(error.message));
      }}><label>Invitation token<input name="token" required minLength={30}/></label>
        <button className="button outline-button compact">Accept invitation</button>
        {inviteError && <p role="alert" className="errors">{inviteError}</p>}
      </form>
    </details>
    {current && <WorkspaceDetail key={current.id} current={current} initialPlan={initialPlan}/>}
  </>;
}

function WorkspaceDetail({ current, initialPlan }: { current: Membership; initialPlan?: PlanId }) {
  const root = "workspaces/" + current.id + "/";
  const admin = current.role !== "member";
  const owner = current.role === "owner";
  const [runs, setRuns] = useState<Run[]>([]);
  const [monitors, setMonitors] = useState<Monitor[]>([]);
  const [alerts, setAlerts] = useState<Notice[]>([]);
  const [team, setTeam] = useState<TeamMember[]>([]);
  const [tokens, setTokens] = useState<Token[]>([]);
  const [billing, setBilling] = useState<Billing>();
  const [analytics, setAnalytics] = useState<Analytics>();
  const [selected, setSelected] = useState("");
  const [result, setResult] = useState<RunResult>();
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [iam, setIam] = useState("");
  const [createdKey, setCreatedKey] = useState("");
  const [invitation, setInvitation] = useState("");
  const [tab, setTab] = useState<"runs" | "monitor" | "settings">(initialPlan ? "settings" : "runs");

  const refresh = useCallback(async () => {
    const [nextRuns, nextMonitors, nextAlerts, nextTeam] = await Promise.all([
      api<Run[]>(root + "scans"), api<Monitor[]>(root + "monitors"), api<Notice[]>(root + "alerts"),
      api<TeamMember[]>(root + "members"),
    ]);
    setRuns(nextRuns); setMonitors(nextMonitors); setAlerts(nextAlerts); setTeam(nextTeam);
    if (admin) {
      const [nextKeys, nextAnalytics] = await Promise.all([api<Token[]>(root + "keys"), api<Analytics>(root + "analytics")]);
      setTokens(nextKeys); setAnalytics(nextAnalytics);
    }
    if (owner) setBilling(await api<Billing>(root + "billing"));
  }, [root, admin, owner]);

  useEffect(() => { void Promise.resolve().then(refresh).catch((error: Error) => setError(error.message)); }, [refresh]);
  useEffect(() => {
    if (!selected) return;
    const stream = new EventSource("/api/" + root + "scans/" + selected + "/stream");
    const load = () => api<RunResult>(root + "scans/" + selected).then((data) => {
      setResult(data); setStatus(data.status);
      if (data.status === "completed" || data.status === "failed") stream.close();
    }).catch((error: Error) => setError(error.message));
    void load();
    stream.addEventListener("scan", (event: MessageEvent<string>) => {
      const data = JSON.parse(event.data) as RunResult;
      setStatus(data.status);
      if (data.error) setError(data.error);
      if (data.status === "completed" || data.status === "failed") {
        void load();
        void refresh().catch((error: Error) => setError(error.message));
        stream.close();
      }
    });
    return () => stream.close();
  }, [selected, root, refresh]);

  async function perform(action: () => Promise<void>) {
    setError(""); setMessage("");
    try { await action(); }
    catch (error) { setError(error instanceof Error ? error.message : "Request failed."); }
  }

  function selectRun(id: string) { setResult(undefined); setStatus("loading"); setSelected(id); }

  function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = new FormData(event.currentTarget).get("bundle");
    if (!(file instanceof File) || !file.size) return;
    void perform(async () => {
      setStatus("uploading");
      const data = await api<{ id: string }>(root + "scans/bundle", {
        method: "POST", headers: { "content-type": "application/zip" }, body: file,
      });
      selectRun(data.id); await refresh();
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
      try { rates = JSON.parse(otherRates) as Record<string, string | number>; }
      catch { setError("Enter a valid JSON storage-rate map."); return; }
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
      if (action === "policy") { setIam(JSON.stringify(await api("iam", jsonPost(config)), null, 2)); return; }
      if (action === "monitor") {
        await api(root + "monitors", jsonPost({ name: value(input, "name") || config.scope.prefix,
          schedule_hours: Number(value(input, "hours")), config }));
        setMessage("Monitor scheduled."); await refresh(); return;
      }
      const data = await api<{ id: string }>(root + "scans/live", jsonPost(config));
      setTab("runs"); selectRun(data.id); await refresh();
    });
  }

  return <div className="workspace-console">
    <aside className="workspace-rail" aria-label="Workspace navigation">
      <div className="workspace-rail-label"><Layers3 size={15}/> LAKEHOUSE CONTROL</div>
      <div className="segmented page-tabs" aria-label="Workspace view">
        <button aria-pressed={tab === "runs"} onClick={() => setTab("runs")}><BookOpenCheck size={16}/> Evidence runs</button>
        <button aria-pressed={tab === "monitor"} onClick={() => setTab("monitor")}><Activity size={16}/> Catalog monitor</button>
        <button aria-pressed={tab === "settings"} onClick={() => setTab("settings")}><KeyRound size={16}/> Team &amp; billing</button>
      </div>
    </aside>
    <div className="workspace-stage">
    <div aria-live="polite">{error && <p className="errors" role="alert">{error}</p>}{message && <p className="inline-note">{message}</p>}</div>
    {tab === "runs" && <>
      <div className="workspace-grid">
        <form className="surface form-stack" onSubmit={upload}>
          <h2>Upload an offline bundle</h2>
          <p>Capture Iceberg metadata and object-version inventory with the Inspector CLI.</p>
          <label>Metadata ZIP<input name="bundle" type="file" accept=".zip,application/zip" required/></label>
          <button className="button solid compact" disabled={status === "uploading"}><Upload size={16}/> Queue analysis</button>
          <Link href="/api/demo/polaris/bundle" download prefetch={false}>Download a sample bundle</Link>
        </form>
        <div className="surface"><h2>Run history</h2>
          {runs.length ? <div className="dashboard-list">{runs.map(run => <button key={run.id} className="run-row" onClick={() => selectRun(run.id)}>
            <span>{run.kind} <small>{new Date(run.created_at).toLocaleString()}</small></span><strong>{run.status}</strong></button>)}</div> :
            <p>Upload a bundle to start your first evidence run.</p>}
        </div>
      </div>
      {selected && <div className="surface workspace-report">
        <div className="report-header"><h2>Evidence run</h2><span role="status">{status}</span></div>
        {result?.report && <>
          <ReportView key={result.report.fingerprint} report={result.report} exportBase={"/api/" + root + "scans/" + selected + "/export"}/>
          <div className="inline-actions">
            <a className="button outline-button compact" href={"/api/" + root + "scans/" + selected + "/export/bundle"}>Download replay bundle</a>
            {admin && <button className="button outline-button compact" onClick={() => void perform(async () => {
              await api(root + "scans/" + selected + "/publish", jsonPost({})); setMessage("Fingerprint receipt published."); })}>Publish fingerprint receipt</button>}
          </div>
        </>}
      </div>}
    </>}
    {tab === "monitor" && <>
      {admin && <form className="surface form-stack" onSubmit={live}>
        <h2>Connect a read-only scope</h2><p>Use one dedicated prefix and list every current table owner for that prefix. Keep the workspace ID as the AWS role ExternalId.</p>
        <code className="wrap">{current.id}</code>
        <div className="field-grid">
          <label>Connection<select name="connection"><option value="aws">AWS S3 / Glue</option><option value="minio">Operator-assigned MinIO</option></select></label>
          <label>AWS region<input name="region" defaultValue="us-east-1" required/></label>
          <label>Bucket<input name="bucket" required/></label><label>Literal prefix<input name="prefix" required/></label>
          <label>Read-only role ARN<input name="role"/></label><label>Glue catalog account ID<input name="catalog"/></label>
          <label>Glue namespaces (one per line)<textarea name="namespaces"/></label>
          <label>Current metadata S3 URIs (one per line)<textarea name="metadata"/></label>
          <label>Baseline metadata S3 URIs (one per line)<textarea name="baseline"/></label>
          <label>Explicit target S3 URIs (optional, one per line)<textarea name="targets"/></label>
          <label>Baseline table, partition or window selector (optional JSON)<textarea name="selection" placeholder='{"partition":{"day":"2026-10-01"}}'/></label>
          <label>Standard monthly storage rate in USD<input name="rate" type="number" min="0" step="0.00001" defaultValue="0.023" required/></label>
          <label>Billing unit<select name="rateUnit"><option value="GiB">GiB (AWS S3)</option><option value="GB">Decimal GB</option></select></label>
          <label>Other storage-class rates (optional JSON)<textarea name="otherRates" placeholder='{"STANDARD_IA":"0.0125"}'/></label>
          <label>Schedule interval (hours)<input name="hours" type="number" min="1" max="168" defaultValue="24" required/></label>
          <label>Monitor name<input name="name" maxLength={100}/></label>
          <label className="check"><input name="ownership" type="checkbox"/> I verified all table owners for this prefix are included.</label>
          <label className="check"><input name="emptyScope" type="checkbox"/> I verified there are no active table owners in this dropped scope.</label>
          <label className="check"><input name="pending" type="checkbox"/> Lifecycle processing is still pending.</label>
        </div>
        <div className="inline-actions"><button className="button solid compact" value="scan"><Cloud size={16}/> Run live scan</button>
          <button className="button outline-button compact" value="monitor">Schedule monitor</button>
          <button className="button outline-button compact" value="policy">Generate IAM policy</button></div>
        {iam && <><pre>{iam}</pre><a className="button outline-button compact"
          href={"data:application/json;charset=utf-8," + encodeURIComponent(iam)} download="bergscope-readonly-policy.json">Download IAM policy</a></>}
      </form>}
      <div className="workspace-grid">
        <div className="surface"><h2>Scheduled monitors</h2>
          {monitors.length ? monitors.map(monitor => <div className="run-row" key={monitor.id}>
             <span>{monitor.name} <small>{monitor.scope_state === "needs_confirmation" ? "Paused · confirm the plan scope first" : monitor.scope_state === "outside_scope" ? "Paused · outside the active plan scope" : monitor.enabled ? "Every " + monitor.schedule_hours + " h" : "Disabled"}</small></span>
            {monitor.enabled && admin && <button className="button outline-button compact" onClick={() => void perform(async () => {
              await api(root + "monitors/" + monitor.id, { method: "DELETE" }); await refresh(); })}>Disable</button>}
          </div>) : <p>No monitors scheduled.</p>}
           {monitors.some(monitor => monitor.scope_state !== "allowed") && <p className="inline-note">The Design Partner plan covers one agreed S3 bucket prefix. A monitor waits until that scope is confirmed and will not run outside it. <Link href="/contact">Contact Bergscope to review the scope</Link>.</p>}
        </div>
        <div className="surface"><h2>Alerts</h2>{alerts.length ? alerts.map(alert =>
          <button className="run-row" key={alert.run_id + alert.kind} onClick={() => { setTab("runs"); selectRun(alert.run_id); }}>
            {alert.kind.replaceAll("_", " ")} <ArrowRight size={15}/></button>) : <p>No alerts yet.</p>}</div>
      </div>
    </>}
    {tab === "settings" && <div className="workspace-grid">
      <div className="surface"><h2>Team</h2>{team.map(member => <div className="run-row" key={member.id}>{member.email}<strong>{member.role}</strong>
        {owner && member.role !== "owner" && <button className="button outline-button compact" onClick={() => void perform(async () => {
          await api(root + "members/" + member.id, { method: "DELETE" }); await refresh(); })}>Remove</button>}</div>)}
        {owner && <form className="form-stack" onSubmit={event => {
          event.preventDefault(); const data = new FormData(event.currentTarget);
          void perform(async () => { const created = await api<{ invitation: string }>(root + "members",
            jsonPost({ email: value(data, "email"), role: value(data, "role") })); setInvitation(created.invitation); });
        }}><label>Teammate email<input name="email" type="email" required/></label>
          <label>Role<select name="role"><option value="member">Member</option><option value="admin">Admin</option></select></label>
          <button className="button outline-button compact">Create invitation</button></form>}
        {invitation && <p>Share this single-use token privately with the intended teammate. <code className="wrap">{invitation}</code></p>}
      </div>
      {admin && <div className="surface"><h2>API keys</h2>
        {tokens.map(token => <div className="run-row" key={token.id}><span>{token.label}<small className="muted">Expires {token.expires_at ? new Date(token.expires_at).toLocaleDateString() : "never (legacy key)"} · Last used {token.last_used_at ? new Date(token.last_used_at).toLocaleString() : "never"}</small></span><button className="button outline-button compact"
          onClick={() => void perform(async () => { await api(root + "keys/" + token.id, { method: "DELETE" }); await refresh(); })}>Revoke</button></div>)}
        <form className="form-stack" onSubmit={event => {
          event.preventDefault(); const data = new FormData(event.currentTarget);
          void perform(async () => { const key = await api<{ token: string }>(root + "keys", jsonPost({ name: value(data, "label"), expires_in_days: Number(value(data, "expires")) }));
            setCreatedKey(key.token); await refresh(); });
        }}><label>Key label<input name="label" minLength={2} required/></label><label>Expires after<select name="expires" defaultValue="90"><option value="30">30 days</option><option value="90">90 days</option><option value="365">365 days</option></select></label><button className="button outline-button compact">Create key</button></form>
        {createdKey && <p>Copy this key now; it is shown once. <code className="wrap">{createdKey}</code></p>}
      </div>}
        {owner && billing && <div className="surface"><h2>Subscription</h2><p>{billing.account ? billing.account.plan + " · " + billing.account.status : "Explorer allowance"} · {billing.runLimit} evidence runs/month · {billing.tableLimit} Iceberg tables/capture · {billing.monitorLimit} scheduled monitors</p>
          {billing.account?.plan === "design_partner" && ["active", "trialing", "on_trial", "trial"].includes(billing.account.status) && <p className="inline-note">Design Partner scope: {billing.scope ? <code>s3://{billing.scope.bucket}/{billing.scope.prefix}</code> : "Not confirmed yet. The first scan or monitor configuration locks one prefix after it is agreed."}</p>}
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
        {billing.providers.length ? <form className="form-stack" onSubmit={event => {
          event.preventDefault(); const data = new FormData(event.currentTarget);
          void perform(async () => { const result = await api<{ url: string }>(root + "billing/checkout",
            jsonPost({ provider: value(data, "provider"), plan: value(data, "plan") }));
            trackAnalyticsEvent("checkout_started", { provider: value(data, "provider"), plan: value(data, "plan"), transport_type: "beacon" });
            window.location.assign(result.url); });
        }}><label>Billing provider<select name="provider">{billing.providers.map(provider => <option key={provider}>{provider}</option>)}</select></label>
          <label>Plan<select name="plan" defaultValue={initialPlan ?? "design_partner"}><option value="design_partner">Design Partner</option><option value="platform">Platform</option><option value="enterprise">Enterprise</option></select></label>
          <button className="button solid compact">Open hosted checkout</button></form> : <p className="inline-note">Hosted checkout is available when a provider is configured.</p>}
        {billing.account?.provider === "stripe" && <button className="button outline-button compact" onClick={() =>
          void perform(async () => { const result = await api<{ url: string }>(root + "billing/portal", jsonPost({})); window.location.assign(result.url); })}>Open billing portal</button>}
        {billing.invoices.map(invoice => <a className="run-row" key={invoice.provider + invoice.provider_invoice}
          href={"/api/" + root + "billing/invoices/" + invoice.provider + "/" + encodeURIComponent(invoice.provider_invoice)}>
          {invoice.provider_invoice} <strong>PDF workpaper</strong></a>)}
      </div>}
      {analytics && <div className="surface"><h2>Onboarding &amp; usage</h2>
        <ul><li>Workspace created</li><li>{analytics.timeToValueSeconds === null ? "Pending: complete a first analysis" : "First analysis completed"}</li>
          <li>{monitors.some(item => item.enabled) ? "Monitor active" : "Optional: schedule a read-only monitor"}</li></ul>
        <p>First successful run: {analytics.timeToValueSeconds === null ? "Pending" : Math.round(analytics.timeToValueSeconds / 60) + " min"}</p>
        <p>{analytics.retention90Days.active_days} active days · {analytics.retention90Days.active_weeks} active weeks in the past 90 days</p>
        {analytics.events.map(event => <div className="run-row" key={event.name}>{event.name.replaceAll("_", " ")} <strong>{event.count}</strong></div>)}
      </div>}
    </div>}
    </div>
  </div>;
}
