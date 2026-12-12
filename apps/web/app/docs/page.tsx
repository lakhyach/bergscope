import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, BookOpen, Boxes, CheckCircle2, ChevronDown, CloudOff, Download, FileCheck2, Fingerprint, HardDrive, LockKeyhole, Upload } from "lucide-react";

export const metadata: Metadata = {
  title: "Documentation",
  description: "Learn how to inspect Apache Iceberg metadata, reconcile observed object versions, read Bergscope findings, and verify signed workpapers.",
  alternates: { canonical: "/docs" },
};

const chapters = [
  { id: "evidence-model", n: "01", icon: Boxes, title: "Evidence model", text: "How table metadata, observed object versions, and a bounded workpaper fit together." },
  { id: "storage-review", n: "02", icon: HardDrive, title: "Storage and retention review", text: "A safe way to reason about orphan candidates, snapshot expiration, and noncurrent versions." },
  { id: "inspection", n: "03", icon: Upload, title: "Run an inspection", text: "Choose a synthetic example, offline metadata bundle, or a scoped read-only workspace run." },
  { id: "workpapers", n: "04", icon: FileCheck2, title: "Export and verify", text: "Download reports and confirm their signature and fingerprint independently." },
  { id: "api-integration", n: "05", icon: LockKeyhole, title: "API integration", text: "Create a workspace key and call the supported scan, report, monitor, and alert endpoints." },
];

export default function DocsPage() {
  return <div className="docs-layout">
    <aside className="docs-sidebar" aria-label="Documentation navigation">
      <label className="docs-version-label" htmlFor="docs-version">Version</label>
      <div className="docs-version-wrap"><select id="docs-version" aria-label="Documentation version" defaultValue="current"><option value="current">1.0 (current)</option></select><ChevronDown size={15} aria-hidden="true"/></div>
      <nav className="docs-nav-groups" aria-label="Documentation chapters">
        <details open><summary>Introduction</summary><div className="docs-nav-nested"><a href="#overview">Bergscope overview</a><a href="#chapter-evidence-model">Evidence model</a></div></details>
        <details><summary>Inspect Iceberg evidence</summary><div className="docs-nav-nested"><a href="#chapter-evidence-model">Metadata and object state</a><a href="#chapter-storage-review">Storage and retention</a><a href="#reading-a-result">Read a finding</a></div></details>
        <details><summary>Prepare and run a review</summary><div className="docs-nav-nested"><a href="#chapter-inspection">Choose an inspection path</a><a href="#offline-bundles">Offline bundles</a><a href="#live-scans">Live read-only scans</a><a href="#chapter-api-integration">API integration</a></div></details>
        <details><summary>Reports and verification</summary><div className="docs-nav-nested"><a href="#chapter-workpapers">Export a workpaper</a><a href="#verify-reports">Verify a report</a><a href="#limits">Scope and limitations</a></div></details>
        <details><summary>Guides and security</summary><div className="docs-nav-nested"><Link href="/guides/iceberg-orphan-files">Investigate orphan files</Link><Link href="/guides/iceberg-snapshot-retention">Snapshot retention</Link><Link href="/trust">Security boundary</Link><Link href="/contact">Get help</Link></div></details>
      </nav>
      <div className="docs-sidebar-links"><strong>Explore Bergscope</strong><Link href="/product">Product overview</Link><Link href="/calculator">Storage cost calculator</Link><Link href="/reports/polaris">Sample workpaper</Link><Link href="/verify">Report verifier</Link><Link href="/blog">Field notes</Link><Link href="/events">Events and office hours</Link></div>
    </aside>

    <main className="docs-main">
      <div className="docs-breadcrumb"><Link href="/">Home</Link><span>›</span><Link href="/docs">Documentation</Link><span>›</span>Introduction</div>
      <p className="eyebrow"><BookOpen size={15}/> BERGSCOPE DOCUMENTATION</p>
      <h1 id="overview">Start with the evidence boundary.</h1>
      <p className="docs-lede">Bergscope follows declared Iceberg references and compares them with object versions observed in a selected storage scope. The result is a reviewable workpaper that describes its inputs, coverage, findings, and limits.</p>
      <div className="docs-callout"><LockKeyhole size={17}/><p><strong>Read-only by design.</strong> The Inspector reads metadata and lists object state within the permissions and prefix you configure. It does not delete storage objects or copy table-row contents into a workpaper.</p></div>

      <section className="docs-card-grid" aria-label="Documentation chapters">{chapters.map(({id,n,icon:Icon,title,text})=><a className="docs-card" href={`#chapter-${id}`} key={id}>
        <div className="docs-card-heading"><span>{n}</span><Icon size={20}/></div><h2>{title}</h2><p>{text}</p><span className="docs-card-link">Read this chapter <ArrowRight size={14}/></span>
      </a>)}</section>

      <section className="docs-detail" id="chapter-evidence-model">
        <p className="eyebrow">01 · EVIDENCE MODEL</p><h2>Connect catalog intent to what storage returned.</h2>
        <p>Iceberg metadata describes snapshots, manifest lists, manifests, and the data or delete files referenced by a table state. Object storage exposes keys, versions, delete markers, and sizes observed at a point in time. Bergscope records the relationship between those two views for the chosen catalog and prefix.</p>
        <div className="docs-flow" role="img" aria-label="Evidence flow from Iceberg metadata to object-version observations to a signed workpaper">
          <div><Boxes size={19}/><strong>Iceberg metadata</strong><small>Snapshots · manifests · references</small></div><ArrowRight aria-hidden="true"/><div><HardDrive size={19}/><strong>Observed storage</strong><small>Keys · versions · delete markers</small></div><ArrowRight aria-hidden="true"/><div><Fingerprint size={19}/><strong>Workpaper</strong><small>Scope · findings · signature</small></div>
        </div>
        <p>The report is about those recorded inputs and observations. It should not be read as a guarantee that no object exists outside the selected prefix, that all concurrent writes were captured, or that a retention obligation has been satisfied.</p>
      </section>

      <section className="docs-detail" id="chapter-storage-review">
        <p className="eyebrow">02 · STORAGE AND RETENTION REVIEW</p><h2>Keep table retention and object retention distinct.</h2>
        <p>Snapshot expiration changes retained table history. Bucket versioning and lifecycle rules govern different storage states. A key that is absent as a current object can still have noncurrent versions or a delete marker, and an unreferenced candidate can still require an owner’s review.</p>
        <ol><li>Choose the table state, metadata files, bucket, and prefix to review.</li><li>Compare declared data and delete-file references with the object versions returned by the configured source.</li><li>Keep inaccessible, malformed, incomplete, or ambiguously owned results visible as unresolved coverage.</li><li>Review lifecycle rules, active writers, replication, legal holds, and recovery requirements before changing storage.</li></ol>
        <p>For more detail, see the <Link href="/guides/iceberg-orphan-files">orphan-file investigation guide</Link> and the <Link href="/guides/iceberg-snapshot-retention">snapshot retention guide</Link>.</p>
      </section>

      <section className="docs-detail" id="chapter-inspection">
        <p className="eyebrow">03 · INSPECTION WORKFLOW</p><h2>Start with synthetic data, then choose a scoped path.</h2>
        <div className="docs-paths">
          <article><CloudOff size={19}/><h3>Try the public sandbox</h3><p>Run the included synthetic cases to see how retained versions, clean deletion, and inconclusive coverage are presented. Sandbox results contain sample data, not a scan of your account.</p><Link href="/#sandbox">Open the sandbox <ArrowRight size={14}/></Link></article>
          <article id="offline-bundles"><Download size={19}/><h3>Upload an offline bundle</h3><p>Prepare a supported metadata-only ZIP with the files required by the Inspector. Upload only material you are authorized to share; object paths and metadata may be sensitive even when row data is absent.</p><Link href="/workspace">Open workspace <ArrowRight size={14}/></Link></article>
          <article id="live-scans"><CheckCircle2 size={19}/><h3>Configure a live read-only scope</h3><p>Live cloud scans are configured in an authenticated workspace. Use a dedicated least-privilege identity and a literal bucket prefix; confirm the scope and permissions with your storage owner first.</p><Link href="/trust">Review the security boundary <ArrowRight size={14}/></Link></article>
        </div>
      </section>

      <section className="docs-detail" id="chapter-workpapers">
        <p className="eyebrow">04 · EXPORT AND VERIFY</p><h2>Preserve the report and check what it proves.</h2>
        <p>Completed reports can be exported as canonical JSON, human-readable HTML, or PDF. The JSON envelope includes a report fingerprint and signature. Use the public verifier to check the signature against Bergscope’s published verification key and confirm whether the artifact has changed since signing.</p>
        <ol><li>Keep the original JSON artifact when independent verification matters.</li><li>Open <Link href="/verify">Report verifier</Link> and provide the file or fingerprint.</li><li>Confirm the validity result, key identity, and report scope before relying on the workpaper.</li></ol>
        <h3 id="verify-reports">What verification establishes</h3>
        <p>A valid signature establishes integrity and issuer-key consistency. It does not independently prove the source inventory was complete, the scan had every permission, or that an operational deletion is safe.</p>
      </section>

      <section className="docs-detail docs-limits" id="reading-a-result">
        <p className="eyebrow">READING A RESULT</p><h2>Keep the conclusion as bounded as the observation.</h2>
        <p>A useful workpaper records the selected catalog and storage scope, observation time, inputs, available permissions, coverage issues, findings, and classification reasons. “Not observed in this prefix at capture time” is narrower—and more actionable—than claiming that an object cannot exist elsewhere.</p>
        <p>Review reported candidates with the data owner before lifecycle changes or deletion. Account for active jobs, legal retention, replication, recovery objectives, and the permissions available to the scan.</p>
        <Link className="button solid compact" href="/contact">Ask a documentation question <ArrowRight size={15}/></Link>
      </section>

      <section className="docs-detail" id="chapter-api-integration">
        <p className="eyebrow">05 · API INTEGRATION</p><h2>Connect a server-side workflow with a workspace API key.</h2>
        <p>Workspace administrators can create and revoke bearer API keys in <strong>Workspace → Settings → API keys</strong>. New keys expire after a selected period of 1–365 days (90 days by default); the workspace shows each key’s expiry and most recent use. The raw key is shown once; Bergscope stores only its digest. Keys are scoped to one workspace and use the same plan allowances as workspace scans. Keys created before expiration controls were added remain non-expiring until revoked.</p>
        <div className="docs-callout"><LockKeyhole size={17}/><p><strong>Keep API keys on your server.</strong> Do not embed them in browser JavaScript, mobile apps, public repositories, or support messages. Use HTTPS and revoke a key immediately if it may have been exposed.</p></div>
        <h3>Authentication and permissions</h3>
        <p>Send the key in the <code>Authorization: Bearer</code> header. A key grants member-level read access within its own workspace. It can submit an offline bundle and read scans, monitors, and alerts. Live cloud scans and workspace administration remain session-only and require an administrator. Keys do not have custom scopes yet.</p>
        <h3>Submit an offline metadata bundle</h3>
        <p>Build a supported Inspector ZIP with the <Link href="https://github.com/lakhyach/bergscope/tree/main/cli" target="_blank" rel="noreferrer">Bergscope CLI</Link>, then send its bytes directly to the API. A valid request is queued and returns HTTP 202 with a run ID; it is not a synchronous scan result. Poll the run endpoint until it completes, then fetch or export its report. The compressed request limit is 32 MiB and expanded bundle content is limited to 128 MiB. Bundles can contain at most 500 tables, and your plan’s lower per-capture limit applies.</p>
        <pre><code>{`curl --fail-with-body \\
  -H "Authorization: Bearer $BERGSCOPE_API_KEY" \\
  -H "Content-Type: application/zip" \\
  --data-binary @capture.zip \\
  https://bergscope.com/api/workspaces/$WORKSPACE_ID/scans/bundle`}</code></pre>
        <h3>Read runs and export evidence</h3>
        <pre><code>{`curl -H "Authorization: Bearer $BERGSCOPE_API_KEY" \\
  https://bergscope.com/api/workspaces/$WORKSPACE_ID/scans

curl -H "Authorization: Bearer $BERGSCOPE_API_KEY" \\
  https://bergscope.com/api/workspaces/$WORKSPACE_ID/scans/$RUN_ID

curl -L -H "Authorization: Bearer $BERGSCOPE_API_KEY" \\
  https://bergscope.com/api/workspaces/$WORKSPACE_ID/scans/$RUN_ID/export/json`}</code></pre>
        <h3 id="api-endpoints">Workspace endpoints</h3>
        <div className="docs-endpoint-table" role="region" aria-label="Workspace API endpoints" tabIndex={0}><table><thead><tr><th>Method</th><th>Endpoint</th><th>Purpose</th></tr></thead><tbody>
          <tr><td><code>POST</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/bundle</code></td><td>Queue an offline ZIP bundle</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/scans</code></td><td>List the latest 100 runs</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/{"{run}"}</code></td><td>Read run status and report</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/{"{run}"}/export/{"{json|html|pdf}"}</code></td><td>Download a completed report</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/monitors</code> · <code>/alerts</code></td><td>Read monitor and alert state</td></tr>
        </tbody></table></div>
        <h3 id="api-permissions">Key permissions and limits</h3>
        <p>Keys can also read workspace monitors and alerts. Creating or revoking keys, inviting/removing members, starting live cloud scans, changing monitors, and managing billing require an authenticated workspace administrator session. Current keys have workspace-level read and offline-bundle permissions; they do not yet support custom scopes. The key list shows each key’s most recent use, but does not provide a per-key request count. Do not use keys as interactive browser credentials. For routine rotation, create and verify a replacement key before revoking the old one.</p>
        <p>Workspace scan submission is rate-limited to 20 requests per minute. Other service endpoints have separate limits. A <code>401</code> or <code>403</code> usually means the key is missing, expired, invalid, or not authorized for that workspace; <code>413</code> means the request exceeds the upload limit; <code>415</code> means the body is not a ZIP; <code>422</code> means the bundle failed validation; and <code>402</code> indicates a plan allowance was reached.</p>
        <p>For command-line capture and local verification workflows, see the <a href="https://github.com/lakhyach/bergscope/tree/main/cli" target="_blank" rel="noreferrer">open-source Bergscope CLI</a>. Contact <Link href="/contact">Bergscope</Link> if an integration needs an endpoint or permission not listed here.</p>
      </section>

      <section className="docs-detail" id="limits">
        <p className="eyebrow">SCOPE AND LIMITATIONS</p><h2>Inspection is evidence for a decision, not the decision itself.</h2>
        <p>Bergscope currently focuses on Apache Iceberg metadata and observed object-storage versions. It does not execute object deletion, replace your catalog or lifecycle controls, provide legal advice, or certify compliance. Results depend on the source data, requested prefix, provider response, permissions, and capture time.</p>
        <p>Never place AWS secrets, access tokens, or table-row data in a bundle or support message. Use a short-lived or revocable read-only credential for a live review, and follow your organization’s approval process.</p>
      </section>
    </main>

    <aside className="docs-toc" aria-label="On this page"><strong>ON THIS PAGE</strong><a href="#overview">Overview</a><a href="#chapter-evidence-model">Evidence model</a><a href="#chapter-storage-review">Storage and retention</a><a href="#chapter-inspection">Inspection workflow</a><a href="#chapter-workpapers">Signed workpapers</a><a href="#verify-reports">What verification establishes</a><a href="#chapter-api-integration">API integration</a><a href="#api-endpoints">Workspace endpoints</a><a href="#api-permissions">Key permissions and limits</a><a href="#reading-a-result">Reading a result</a><a href="#limits">Scope and limitations</a></aside>
  </div>;
}
