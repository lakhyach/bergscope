import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, BookOpen, Boxes, CheckCircle2, ChevronDown, CloudOff, Download, FileCheck2, Fingerprint, HardDrive, LockKeyhole, Upload, Workflow, ShieldCheck, Database, CircleHelp, KeyRound } from "lucide-react";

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
      <div className="docs-version-wrap"><select id="docs-version" aria-label="Documentation version" defaultValue="current"><option value="current">2.0 (current)</option></select><ChevronDown size={15} aria-hidden="true"/></div>
      <details className="docs-mobile-index">
        <summary>Browse documentation</summary>
        <nav aria-label="Documentation contents">
          <a href="#overview">Introduction and overview</a>
          <a href="#iceberg-graph">How Iceberg works</a>
          <a href="#architecture-diagram">Architecture and concepts</a>
          <a href="#capture-lifecycle">Capture lifecycle</a>
          <a href="#deployment-model">Manage deployments</a>
          <a href="#workspace-ui">Workspace UI</a>
          <a href="#chapter-inspection">Get started</a>
          <a href="#source-requirements">Connect sources</a>
          <a href="#aws-s3">Amazon S3 and AWS Glue</a>
          <a href="#preflight">Check a connection</a>
          <a href="#minio">S3-compatible endpoints</a>
          <a href="#offline-bundles">Offline bundles and CLI</a>
          <a href="#reading-a-result">Explore findings</a>
          <a href="#coverage">Coverage and uncertainty</a>
          <a href="#chapter-workpapers">Reports and verification</a>
          <a href="#chapter-api-integration">API and integrations</a>
          <a href="#api-endpoints">API reference</a>
          <a href="#monitoring">Monitor runs and alerts</a>
          <a href="#permissions">Security and access</a>
          <a href="#plan-allowances">Plans and limits</a>
          <a href="#faq">FAQ and troubleshooting</a>
          <a href="#cli-reference">Reference</a>
          <Link href="/product">Product overview</Link>
          <Link href="/calculator">Storage cost calculator</Link>
          <Link href="/reports/polaris">Sample workpaper</Link>
          <Link href="/verify">Report verifier</Link>
        </nav>
      </details>
      <nav className="docs-nav-groups" aria-label="Documentation chapters">
        <details open><summary>Introduction</summary><div className="docs-nav-nested"><a href="#overview">Bergscope overview</a><a href="#chapter-evidence-model">Evidence model</a><a href="#limits">Product scope and limits</a></div></details>
        <details><summary>Architecture and concepts</summary><div className="docs-nav-nested"><a href="#iceberg-graph">How Iceberg works</a><a href="#architecture-diagram">Service architecture</a><a href="#capture-lifecycle">Capture lifecycle</a><a href="#observation-boundary">Observation boundary</a></div></details>
        <details><summary>Get started</summary><div className="docs-nav-nested"><a href="#chapter-inspection">Choose an inspection path</a><a href="#offline-bundles">Create an offline bundle</a><a href="#live-scans">Run a live read-only scan</a><a href="#first-review">Your first review</a></div></details>
        <details><summary>Manage workspaces</summary><div className="docs-nav-nested"><a href="#deployment-model">Workspace and service model</a><a href="#workspace-ui">Workspace UI</a><a href="#permissions">Members and credentials</a><a href="#plan-allowances">Usage limits</a></div></details>
        <details><summary>Connect sources</summary><div className="docs-nav-nested"><a href="#source-requirements">Supported inputs</a><a href="#aws-s3">Amazon S3 and AWS Glue</a><a href="#preflight">Check a connection</a><a href="#minio">S3-compatible endpoints</a><a href="#offline-bundles">Metadata bundles</a><a href="#permissions">Read-only permissions</a></div></details>
        <details><summary>Explore evidence</summary><div className="docs-nav-nested"><a href="#reading-a-result">Findings and classifications</a><a href="#chapter-storage-review">Storage and retention review</a><a href="#coverage">Coverage and inconclusive results</a><a href="#limits">Scope and limitations</a></div></details>
        <details><summary>Reports and verification</summary><div className="docs-nav-nested"><a href="#chapter-workpapers">Export a workpaper</a><a href="#verify-reports">Verify a report</a><a href="#limits">Interpret report limits</a></div></details>
        <details><summary>API and automation</summary><div className="docs-nav-nested"><a href="#chapter-api-integration">API integration</a><a href="#api-endpoints">Workspace API reference</a><a href="#api-permissions">Key permissions and limits</a><a href="#automation">Automation patterns</a></div></details>
        <details><summary>Monitors and alerts</summary><div className="docs-nav-nested"><a href="#monitoring">Scheduled monitors</a><a href="#alert-email">Opt in to alert email</a><a href="#troubleshooting">Failed and delayed runs</a><a href="#plan-allowances">Monitor allowances</a></div></details>
        <details><summary>Security and access</summary><div className="docs-nav-nested"><a href="#permissions">Permissions and credentials</a><Link href="/trust">Security boundary</Link><Link href="/privacy">Privacy</Link></div></details>
        <details><summary>Plans and limits</summary><div className="docs-nav-nested"><a href="#plan-allowances">Usage allowances</a><Link href="/pricing">Compare plans</Link></div></details>
        <details><summary>FAQ and troubleshooting</summary><div className="docs-nav-nested"><a href="#faq">Frequently asked questions</a><a href="#troubleshooting">Troubleshooting</a><Link href="/contact">Get help</Link></div></details>
        <details><summary>Reference</summary><div className="docs-nav-nested"><a href="#api-endpoints">Workspace API</a><a href="#cli-reference">CLI commands and bundles</a><a href="#troubleshooting">Errors and troubleshooting</a><a href="#faq">Frequently asked questions</a></div></details>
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

      <section className="docs-detail" id="iceberg-graph">
        <p className="eyebrow">ICEBERG CONCEPTS</p><h2>Follow the table’s metadata graph before comparing storage.</h2>
        <p>An Iceberg catalog points to a table’s current metadata JSON. That metadata records table properties and snapshots. A snapshot points to a manifest list; the list points to manifests; and manifest entries identify the data files and delete files used by that snapshot. Bergscope follows these references to learn which object paths the selected table state declares.</p>
        <div className="docs-iceberg-flow" role="img" aria-label="Iceberg reference chain from catalog pointer through table metadata, snapshot manifest list, manifests, and data or delete files">
          <div><Database size={18}/><strong>Catalog pointer</strong><small>Current metadata location</small></div><ArrowRight aria-hidden="true"/>
          <div><Boxes size={18}/><strong>Metadata JSON</strong><small>Table state and snapshots</small></div><ArrowRight aria-hidden="true"/>
          <div><Workflow size={18}/><strong>Manifest graph</strong><small>Snapshot → list → manifests</small></div><ArrowRight aria-hidden="true"/>
          <div><HardDrive size={18}/><strong>File references</strong><small>Data files and delete files</small></div>
        </div>
        <p>Object storage is observed separately. Its current versions, noncurrent versions, and delete markers are compared with the paths reached from the selected snapshot. A path that is not referenced by the captured table state is only a review candidate: another table, an active writer, a recovery copy, or an incomplete capture may still explain it.</p>
        <div className="docs-callout"><ShieldCheck size={17}/><p><strong>Keep the boundary in view.</strong> This graph describes the metadata and storage responses included in one capture. It does not discover every catalog, bucket, replica, backup, or legal-retention obligation in an organization.</p></div>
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

      <section className="docs-detail" id="deployment-model">
        <p className="eyebrow">DEPLOYMENT MODEL</p><h2>Use Bergscope as a hosted review service.</h2>
        <p>The workspace, API, queue, and report verifier are operated as Bergscope services. Customers connect an explicitly scoped AWS role or submit a supported offline bundle; the open-source CLI can also acquire metadata and object inventory from AWS or a configured S3-compatible endpoint.</p>
        <p>Bergscope does not currently publish a customer-managed Helm chart or a self-hosted enterprise distribution. If a review requires the service to run inside a private network or customer-controlled account, confirm that deployment requirement with Bergscope before selecting a plan. Apache Gravitino installation instructions do not apply to this product.</p>
      </section>

      <section className="docs-detail" id="workspace-ui">
        <p className="eyebrow">WORKSPACE UI</p><h2>Keep each review and its access inside one workspace.</h2>
        <p>The workspace is the home for uploaded captures, scan status, reports, monitor configuration, alerts, members, and API keys. Start with a synthetic example, then create a workspace for a real scope. Workspace owners can invite teammates, configure a connection, and manage keys from workspace settings.</p>
        <ol><li>Use a dedicated workspace for each operational boundary or customer engagement.</li><li>Choose an S3 bucket and literal prefix, and confirm that the plan permits the scope.</li><li>Review the run status and coverage before interpreting findings.</li><li>Export the report and preserve its capture context for an auditor or data owner.</li></ol>
        <p>Workspace membership does not expand the storage permissions granted to a scan. Provider permissions, selected scope, and plan allowances remain independent controls.</p>
        <h3 id="governed-review">Governed review and decision history</h3>
        <p>Workspace administrators can open one review case for a completed report and optionally assign it to a workspace member. The case stores the report fingerprint; assignments while a case is open, approvals, rejections, requests for more evidence, and reopen actions appear in a chronological event history. The assigned reviewer or an administrator can decide. Rejected and evidence-request decisions require a brief reason.</p>
        <p>A decision records the team’s review of that signed artifact. It does not change the report, expand scan coverage, establish regulatory compliance, or perform a storage operation. Review cases and their history are removed when their workspace or source run is deleted.</p>
        <p>Download the review packet to share the signed report and its fingerprint-linked event history with an auditor. The packet is private to workspace members and contains the original report envelope for independent signature verification. The public verifier also checks that the case and event rows refer to that signed report. New version 1.1 packets also sign the exported review history. Verify the packet issuer independently. Older version 1.0 packets do not authenticate review rows. Uploading a packet sends it to Bergscope for the verification request; it is not retained by the verifier.</p>
      </section>

      <section className="docs-detail" id="chapter-workpapers">
        <p className="eyebrow">04 · EXPORT AND VERIFY</p><h2>Preserve the report and check what it proves.</h2>
        <p>Completed reports can be exported as canonical JSON, human-readable HTML, or PDF. The JSON envelope includes a report fingerprint and signature. Use the public verifier to check a report or review packet and to look up a published fingerprint receipt.</p>
        <ol><li>Keep the original JSON artifact when independent verification matters.</li><li>Open <Link href="/verify">Report verifier</Link> and provide the report or review packet.</li><li>For a packet, check the report and packet signatures and fingerprint links. Version 1.1 signs the exported history; for version 1.0, validate decisions with the issuing workspace.</li><li>Confirm key identity, report scope, and coverage limits before relying on the workpaper.</li></ol>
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
        <p>Workspace administrators can create and revoke bearer API keys in <strong>Workspace → API keys</strong>. Assign only the permissions that an integration needs. New keys default to scan-result read access and expire after a selected period of 1–365 days (90 days by default); the workspace shows each key’s permissions, expiry, and most recent use. The raw key is shown once; Bergscope stores only its digest. Keys are scoped to one workspace and use that workspace’s plan allowances. Keys created before permission controls were added retain their existing permissions until revoked.</p>
        <div className="docs-callout"><LockKeyhole size={17}/><p><strong>Keep API keys on your server.</strong> Do not embed them in browser JavaScript, mobile apps, public repositories, or support messages. Use HTTPS and revoke a key immediately if it may have been exposed.</p></div>
        <h3>Authentication and permissions</h3>
        <p>Send the key in the <code>Authorization: Bearer</code> header. Permissions are enforced by the API on every request: <code>scans:read</code>, <code>scans:create</code>, <code>bundles:read</code>, <code>monitors:read</code>, <code>alerts:read</code>, and <code>reviews:read</code>. Original uploaded metadata bundles require their separate <code>bundles:read</code> permission. A key without the required permission receives HTTP 403. Live cloud scans, workspace administration, review decisions, billing, and changes to monitors remain session-only.</p>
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
  https://bergscope.com/api/workspaces/$WORKSPACE_ID/scans/$RUN_ID/export/json

curl -L -H "Authorization: Bearer $BERGSCOPE_API_KEY" \\
  https://bergscope.com/api/workspaces/$WORKSPACE_ID/scans/$RUN_ID/export/triage-csv

curl -G -H "Authorization: Bearer $BERGSCOPE_API_KEY" \
  --data-urlencode "path=s3://example-bucket/path/to/file" \
  https://bergscope.com/api/workspaces/$WORKSPACE_ID/scans/$RUN_ID/export/lineage-csv`}</code></pre>
        <p>The review queue CSV ranks priced candidates by estimated monthly cost, followed by unpriced candidates and excluded findings. It includes the source report fingerprint and a suggested review step. It does not authorize deletion or guarantee savings.</p>
        <p>The lineage CSV includes captured table, snapshot, source and metadata references with the report fingerprint. The optional <code>path</code> parameter matches an exact object path. An empty result means no matching reference was captured; check coverage before drawing conclusions.</p>
        <h3 id="api-endpoints">Workspace endpoints</h3>
        <div className="docs-endpoint-table" role="region" aria-label="Workspace API endpoints" tabIndex={0}><table><thead><tr><th>Method</th><th>Endpoint</th><th>Purpose</th></tr></thead><tbody>
          <tr><td><code>POST</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/bundle</code></td><td>Queue an offline ZIP bundle</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/scans</code></td><td>List the latest 100 runs</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/{"{run}"}</code></td><td>Read run status and report</td></tr>
          <tr><td><code>DELETE</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/{"{run}"}</code></td><td>Permanently delete a terminal run and linked workspace history (admin session only; no quota refund)</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/{"{run}"}/export/{"{json|html|pdf|csv|triage-csv|lineage-csv}"}</code></td><td>Download a completed report or review export</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/monitors</code></td><td>Read monitor state and history (<code>monitors:read</code>)</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/monitors/{"{monitor}"}/history/export</code></td><td>Download a signed drift packet for up to 50 completed monitor observations (<code>monitors:read</code>)</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/alerts</code></td><td>Read alert state (<code>alerts:read</code>)</td></tr>
<tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/alert-incidents</code></td><td>Read grouped monitor incidents, occurrence counts, timestamps, current state, and latest run (<code>alerts:read</code>)</td></tr>
<tr><td><code>POST</code></td><td><code>/api/workspaces/{"{workspace}"}/alert-incidents/{"{incident}"}/acknowledge</code></td><td>Acknowledge a grouped incident for team handoff (admin session required; API keys cannot use this action)</td></tr>
          <tr><td><code>POST</code></td><td><code>/api/workspaces/{"{workspace}"}/alerts/{"{run}"}/{"{kind}"}/acknowledge</code></td><td>Acknowledge a reviewed alert (admin session required; API keys cannot use this action)</td></tr>
          <tr><td><code>GET</code>/<code>PUT</code></td><td><code>/api/workspaces/{"{workspace}"}/notification-preferences</code></td><td>Read or change the signed-in member’s email alert preference (workspace session required)</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/alert-deliveries</code></td><td>Read the latest delivery states (workspace admin session required)</td></tr>
          <tr><td><code>POST</code></td><td><code>/api/workspaces/{"{workspace}"}/alert-deliveries/{"{delivery}"}/retry</code></td><td>Retry an opted-in member’s failed email delivery (workspace admin session required)</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/{"{run}"}/reviews</code></td><td>Read a report’s review case and decision history</td></tr>
          <tr><td><code>GET</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/{"{run}"}/reviews/export</code></td><td>Download the signed report and fingerprint-linked review history as JSON</td></tr>
          <tr><td><code>POST</code></td><td><code>/api/workspaces/{"{workspace}"}/scans/{"{run}"}/reviews</code></td><td>Open or update a fingerprint-bound review case (workspace session required)</td></tr>
        </tbody></table></div>
        <p>Run deletion requires an authenticated workspace owner or administrator session; API keys cannot use it. A queued or running run returns <code>409</code> and remains intact. Deleting a completed or failed run removes its stored bundle and report plus linked workspace review, alert, and monitor-snapshot history. It does not refund the allowance, and any separately published public fingerprint receipt remains available.</p>
        <h3 id="api-permissions">Key permissions and limits</h3>
        <p>Use <code>scans:read</code> for run status and report exports; <code>scans:create</code> only for offline bundle submission; <code>bundles:read</code> for downloading the original uploaded metadata; and <code>monitors:read</code>, <code>alerts:read</code>, and <code>reviews:read</code> for those respective read paths. Review decisions, alert acknowledgement, creating or revoking keys, inviting/removing members, starting live cloud scans, changing monitors, and managing billing require an authenticated workspace session. Legacy keys retain the pre-scope permissions shown in the settings list until revoked. The key list shows the most recent use and a cumulative count of requests that passed key authentication and the route’s permission check; the count is not a billing meter or a count of successful responses. Do not use keys as interactive browser credentials. For routine rotation, create and verify a replacement key before revoking the old one.</p>
        <p>Workspace scan submission is rate-limited to 20 requests per minute. Other service endpoints have separate limits. A <code>401</code> or <code>403</code> usually means the key is missing, expired, invalid, or not authorized for that workspace; <code>413</code> means the request exceeds the upload limit; <code>415</code> means the body is not a ZIP; <code>422</code> means the bundle failed validation; and <code>402</code> indicates a plan allowance was reached.</p>
        <p>For command-line capture and local verification workflows, see the <a href="https://github.com/lakhyach/bergscope/tree/main/cli" target="_blank" rel="noreferrer">open-source Bergscope CLI</a>. Contact <Link href="/contact">Bergscope</Link> if an integration needs an endpoint or permission not listed here.</p>
      </section>

      <section className="docs-detail" id="limits">
        <p className="eyebrow">SCOPE AND LIMITATIONS</p><h2>Inspection is evidence for a decision, not the decision itself.</h2>
        <p>Bergscope currently focuses on Apache Iceberg metadata and observed object-storage versions. It does not execute object deletion, replace your catalog or lifecycle controls, provide legal advice, or certify compliance. Results depend on the source data, requested prefix, provider response, permissions, and capture time.</p>
        <p>Never place AWS secrets, access tokens, or table-row data in a bundle or support message. Use a short-lived or revocable read-only credential for a live review, and follow your organization’s approval process.</p>
      </section>

      <section className="docs-detail" id="architecture-diagram">
        <p className="eyebrow"><Workflow size={14}/> ARCHITECTURE</p><h2>A review follows data references; it does not sit in the query path.</h2>
        <p>The customer chooses a bounded scope. Bergscope accepts an offline metadata bundle or uses a configured, read-only source connection, then queues analysis and stores a signed report for the workspace. Storage access uses the customer-authorized source identity; the product does not sit in an engine’s query path.</p>
        <div className="docs-architecture-stack" role="img" aria-label="Bergscope architecture: a workspace user or CLI sends a scoped request to the web and API layer; the task queue hands work to the evidence worker; the worker reads authorized Iceberg metadata and object storage and stores a signed result in the workspace database">
          <div className="docs-architecture-clients">
            <div><KeyRound size={18}/><strong>Workspace user</strong><small>Choose a source and scope</small></div>
            <div><Workflow size={18}/><strong>CLI or API client</strong><small>Submit a metadata bundle</small></div>
          </div>
          <div className="docs-architecture-connector" aria-hidden="true"><span/><span/></div>
          <div className="docs-architecture-service">
            <strong>Bergscope application</strong>
            <div className="docs-architecture-services">
              <div><Database size={17}/><b>Web and API</b><small>Workspace auth · validation</small></div>
              <div><Workflow size={17}/><b>Task queue</b><small>Accepted scan jobs</small></div>
              <div><Fingerprint size={17}/><b>Evidence worker</b><small>Parse · reconcile · sign</small></div>
            </div>
            <small className="docs-architecture-note">Queue and persistence use managed service dependencies configured for the deployment.</small>
          </div>
          <div className="docs-architecture-connector docs-architecture-connector-down" aria-hidden="true"><span/><span/></div>
          <div className="docs-architecture-sources">
            <div><Boxes size={18}/><strong>Iceberg inputs</strong><small>Metadata bundle or AWS Glue roots</small></div>
            <div><HardDrive size={18}/><strong>Object storage</strong><small>Authorized S3 scope and versions</small></div>
            <div><FileCheck2 size={18}/><strong>Workspace record</strong><small>Findings · scope · signed export</small></div>
          </div>
        </div>
        <p>Each capture is limited to the selected tables, prefix, time, provider response, and permissions. Reports retain their scope and coverage so a reviewer can distinguish an observed result from an inaccessible or unresolved object. A finding is evidence for review; it is not an instruction or authorization to delete data.</p>
      </section>

      <section className="docs-detail" id="capture-lifecycle">
        <p className="eyebrow">CAPTURE LIFECYCLE</p><h2>From a selected table set to a verifiable workpaper.</h2>
        <ol><li><strong>Select a scope.</strong> Identify the workspace, catalog or bundle, table set, and permitted object prefix.</li><li><strong>Collect metadata.</strong> Read Iceberg metadata files needed to follow snapshot, manifest-list, manifest, and file references.</li><li><strong>Observe storage.</strong> List object keys and versions available through the configured provider permissions.</li><li><strong>Reconcile.</strong> Compare declared references and observed inventory while retaining unknown or incomplete cases as such.</li><li><strong>Review and export.</strong> Inspect classifications, coverage notes, estimates, and report scope; export and verify the signed artifact as needed.</li></ol>
        <div className="docs-callout"><ShieldCheck size={17}/><p><strong>Human review remains part of the workflow.</strong> Findings can identify candidates and evidence; they do not authorize deletion or replace the organization’s retention, legal-hold, or recovery approval process.</p></div>
      </section>

      <section className="docs-detail" id="observation-boundary">
        <p className="eyebrow">OBSERVATION BOUNDARY</p><h2>Every result is limited by what the capture could see.</h2>
        <p>Observations are tied to a capture time, configured catalog and storage scope, provider response, and granted permissions. Concurrent writes, inaccessible versions, expired credentials, unsupported metadata, or prefixes outside the selection can limit coverage. Bergscope records uncertainty rather than interpreting missing access as proof of absence.</p>
        <div className="docs-paths"><article id="coverage"><CheckCircle2 size={19}/><h3>Observed</h3><p>The required source response was available for the selected scope and the report records the corresponding evidence.</p></article><article><CircleHelp size={19}/><h3>Inconclusive</h3><p>Missing, ambiguous, unsupported, or inaccessible inputs prevent a confident classification. Resolve the coverage issue and capture again.</p></article><article><LockKeyhole size={19}/><h3>Out of scope</h3><p>Resources beyond the selected catalog, prefix, time, or credentials are not represented by the report.</p></article></div>
      </section>

      <section className="docs-detail" id="source-requirements">
        <p className="eyebrow">CONNECT SOURCES</p><h2>Prepare the smallest useful read-only scope.</h2>
        <p>Current workflows focus on Apache Iceberg tables and S3 object state: hosted live scans can use a customer-owned AWS role when Bergscope’s hosted AWS caller identity is configured, and—when the operator has enabled a workspace scope—an S3-compatible MinIO endpoint. AWS Glue can supply table roots for a live AWS scan. When hosted AWS access is unavailable, the CLI can capture with your local AWS identity and submit the metadata-only bundle to your workspace for analysis and a signed report.</p>
        <p>Azure Data Lake Storage, Google Cloud Storage, Hive/JDBC catalogs, Lance, Hudi, Paimon, Kafka, and the Gravitino/Trino/Spark/Flink connector suite are not current Bergscope integrations. They should not be treated as supported just because they appear in documentation for another metadata platform.</p>
        <h3 id="aws-s3">Amazon S3 and compatible storage</h3><p>For a live review, configure the workspace with the supported provider connection and a narrowly scoped identity. Grant only the list and metadata reads required by the configured inspection. Confirm bucket versioning, prefix boundaries, encryption behavior, and any cross-account role assumptions with the storage owner. Never paste long-lived credentials into a bundle or a support request.</p>
        <h3 id="customer-run-capture">Capture with your own AWS identity</h3><p>This workflow keeps AWS credentials in your terminal or CI runner. Create a workspace API key in <strong>Workspace → API keys</strong> with only <code>scans:create</code> and <code>scans:read</code>, then install the CLI from the <a href="https://github.com/lakhyach/bergscope">Bergscope source repository</a>. Set <code>BERGSCOPE_API_KEY</code> in your secret manager and run:</p><pre><code>{`iceberg-ledger submit \\
  --workspace YOUR-WORKSPACE-ID \\
  --bucket example-lake --prefix warehouse/events \\
  --catalog 123456789012 --namespace analytics \\
  --region us-east-1 --out reports/iceberg-review.json`}</code></pre><p>The CLI captures through the local AWS credential chain, uploads one metadata-only bundle, waits for the queued workspace run, verifies the returned report signature, and saves the report. An accepted submission consumes one monthly run. The workspace retains its uploaded bundle and report until an administrator deletes the run; metadata bundles can contain object paths and file statistics, so handle them as customer evidence. If the network fails or the CLI wait expires after upload, check workspace run history before retrying to avoid submitting a duplicate capture. This does not make missing permissions or incomplete inventory conclusive.</p>
        <h3 id="lifecycle-context">Lifecycle context in live reports</h3><p>When a live S3 capture can read the provider settings, its signed report records the lifecycle configuration status, sanitized overlapping schedule fields, bucket versioning, and bucket-level Object Lock status. A bounded deterministic sample may show how many observed versions are older than a simple prefix-only age threshold. The sample is not a lifecycle eligibility decision and does not show whether S3 has finished processing a rule. Conditional tag or size filters, individual legal holds, and asynchronous provider state are not evaluated. The provider settings are read after the inventory capture, so they are not an atomic snapshot.</p>
        <p>If configuration access is denied, the report says it was unavailable. An offline bundle does not contain bucket configuration, so its workpaper says lifecycle context was not recorded. Verify lifecycle behavior, ownership, retention, and recovery requirements with the storage owner before taking action.</p>
        <h3 id="object-lock-review">Object Lock review boundaries</h3><p>Reports preserve bucket-level Object Lock status where observable. They do not establish the retention or legal-hold status of each object version. Ask the storage owner to verify version-level controls before external cleanup. See the <Link href="/blog/object-lock-and-iceberg-retention">Object Lock field note</Link>.</p>
        <h3 id="preflight">Check a connection before scanning</h3><p>Workspace administrators can use <strong>Check connection</strong> in the live-scan form to run a read-only preflight. For hosted AWS scans, Bergscope needs its own AWS caller identity to call STS; the customer role ARN and workspace external ID alone are not sufficient. When hosted AWS access is configured, Bergscope assumes the customer role with the workspace as the external ID, checks bucket versioning, performs a one-entry object-version listing at the selected prefix, and—when AWS Glue is selected—checks a bounded sample of configured namespaces. If the preflight says Bergscope’s hosted AWS identity is unavailable, use the customer-run CLI workflow above or contact support to confirm hosted AWS access. For operator-configured S3-compatible storage, preflight checks the configured bucket and prefix access. The check reports whether these specific calls succeeded; it does not prove that every metadata object or version is readable.</p><p>Preflight is capped at a small number of calls and does not queue a scan, consume a run allowance, save provider credentials, inventory the prefix, or bind a Design Partner workspace to a plan scope. Each hosted live-scan submission and monitor setup also runs these bounded read-only checks on the server; if any check fails, Bergscope returns the sanitized failed checks before queueing a scan, consuming a run allowance, or saving a monitor. Warnings such as suspended or disabled bucket versioning allow setup to continue but mean version-aware evidence may be incomplete. Resolve failures with your storage administrator, then submit again.</p>
        <h3 id="minio">S3-compatible endpoints</h3><p>The CLI accepts a configured S3-compatible endpoint for supported capture workflows. Hosted workspace scans require the provider connection options shown in the workspace. Confirm endpoint compatibility, TLS, region, path-style behavior, version listing, and credentials before relying on a capture. Compatibility with the S3 protocol does not guarantee that every provider exposes identical versioning or permission behavior.</p>
        <h3 id="permissions">Credentials and permissions</h3><p>The generated AWS JSON is the permissions policy for a customer-owned read-only role. It grants scoped bucket listing and version listing, bucket-versioning status, lifecycle configuration and Object Lock context, and reads for Iceberg metadata files under the selected prefix. Lifecycle and Object Lock settings are recorded as context only; Bergscope does not change retention rules or remove objects. When Glue roots are selected, it grants <code>glue:GetTables</code> against the configured catalog and namespaces. Bergscope does not retrieve historical object versions; it lists their metadata and reads current Iceberg metadata through <code>s3:GetObject</code>.</p><p>The policy does not create the role trust relationship or grant the caller <code>sts:AssumeRole</code>. Configure the customer role’s trust policy for the principal running the capture and require the workspace UUID as the external ID. Hosted scans also require Bergscope’s hosted AWS caller identity to be configured. For SSE-KMS-encrypted metadata, the role may need <code>kms:Decrypt</code> scoped to the exact customer-managed key; confirm the key ARN and key policy with your AWS administrator before adding that permission.</p><p>Use a dedicated, revocable identity and review the provider policy before running a capture. A successful authentication does not mean every metadata file was readable; inspect the report’s coverage and errors.</p>
        <h3 id="first-review">Your first review</h3><ol><li>Start with the <Link href="/#sandbox">synthetic sandbox</Link> to understand the report format.</li><li>Choose one Iceberg table and a specific storage prefix for the first real capture.</li><li>Ask the catalog and storage owners to confirm the scope and read-only policy.</li><li>Run a capture, resolve coverage gaps, and have the table owner review candidates.</li><li>Keep the report with the capture context and use the <Link href="/verify">verifier</Link> when checking a downloaded signature.</li></ol>
      </section>

      <section className="docs-detail" id="automation">
        <p className="eyebrow">API AND AUTOMATION</p><h2>Automate collection while keeping approval with your team.</h2>
        <p>The workspace API supports offline bundle submission, run status and report reads, exports, and monitor or alert reads for the key permissions documented above. The Inspector CLI <code>submit</code> command combines customer-owned AWS capture with workspace upload, bounded status polling, and local signed-report verification. For scheduled use, keep the API key in a CI secret manager, limit its permissions to the job, and archive each report with its run identifier and scope.</p>
        <p>Keep retries bounded and avoid submitting duplicate captures on every transient network error. Persist the returned run ID, poll status with a backoff, and treat a failed or partial run as a visible operational state. The API key can submit an offline bundle; it cannot administer workspace settings or call the hosted live-scan endpoint. Use the monitor UI for supported server-scheduled checks, or schedule the customer-run CLI when you need capture to use an AWS identity held only by your team.</p>
      </section>

      <section className="docs-detail" id="monitoring">
        <p className="eyebrow">SCHEDULED MONITORS</p><h2>Repeat a bounded check on a cadence your plan allows.</h2>
        <p>Workspace monitors schedule supported read-only scans for a configured Iceberg and storage scope. The plan controls how many monitors a workspace may keep; configured intervals range from 1 to 168 hours. Check the pricing page for the current monitor quota for each subscription.</p>
        <p>Set a minimum candidate size in bytes when creating a monitor or under its Storage alert threshold setting. A positive candidate size must meet or exceed this value to open a storage alert. Zero preserves alerts for any positive size. Coverage, missing-object and scan-failure alerts remain independent. Changing the threshold does not alter existing reports. An open storage incident remains open when candidates fall below the threshold; a complete observation with zero candidate bytes resolves it.</p>
        <p>The monitor list shows the next scheduled attempt, the latest queued, running, completed, or failed scan, and the most recent success and failure times. If the monthly run allowance is exhausted, Bergscope records a plan-limit event and its retry time without queueing a scan or consuming another run. The workspace labels this as “not run · plan limit”; it is not a scan result or evidence report.</p>
        <p>Before enabling a monitor, confirm that its source role remains valid, the prefix remains in scope, and the cadence matches the change rate and review needs. The workspace history shows completed snapshots and changes in candidate bytes, estimated monthly cost, object/version counts, and findings when the scope, scan settings, and coverage match. If those inputs differ, Bergscope suppresses the comparison and marks the snapshots as not comparable; a coverage gap is never presented as a measured change. You can download the latest 50 observations as a signed JSON drift packet for audit handoff. Review the underlying signed reports before making an operational decision; the packet is an observation record, not a deletion instruction.</p>
<p>Review monitor runs and resulting incidents in the workspace. Bergscope groups repeated findings by monitor and alert type, tracks first and most recent observation times, and keeps each occurrence linked to its run. A condition is resolved only after a later successful observation with complete coverage no longer reports it. Failed or incomplete observations never clear an incident. For live object-store captures, an unstable inventory or unreadable lifecycle configuration also prevents incident resolution. Workspace administrators can acknowledge an incident for team handoff; new occurrences update its count and last-seen time without sending another email for the same still-open condition. Once a complete observation resolves it, a later recurrence opens a new incident. Acknowledging or resolving an incident does not change the scan, report, or underlying storage.</p>
        <p>Open Source observation history on an incident to inspect its retained occurrences, fingerprints and source runs. Load older observations in pages. Assignment history records ownership changes separately.</p>
        <h3 id="alert-email">Opt in to alert email</h3>
<p>Each workspace member can enable email alerts for their own account under <strong>Workspace settings → Alert notifications</strong>. Alerts are off by default. A notification is queued only when a new monitor incident opens, and only for members who opted in at that time. Repeated observations update the incident without sending repeated email; if complete coverage later resolves it and the condition returns, the reopened incident sends a new notification. Messages contain the alert category, workspace name, observation time, and a link to the workspace, but no object paths or source metadata.</p>
        <p>Email delivery uses Bergscope’s configured Resend sender. The scheduler retries transient provider failures with bounded backoff and an idempotency key, and workspace administrators can inspect delivery status or retry a terminal failure. “Accepted by email provider” means Resend accepted the request; it does not guarantee inbox delivery. Disable email alerts at any time in workspace settings.</p>
      </section>

      <section className="docs-detail" id="plan-allowances">
        <p className="eyebrow">PLANS AND LIMITS</p><h2>Plan limits are enforced when work is submitted.</h2>
        <p>Current monthly plan allowances cover accepted customer evidence runs, distinct non-baseline tables per capture, and scheduled monitor counts. Bergscope’s exact official synthetic sample bundles are excluded from the monthly run allowance; changing a sample’s contents means it is treated as a customer upload and counts when accepted. Design Partner workspaces are bound to one agreed S3 bucket prefix after the first accepted scan or monitor. Platform and Enterprise support multiple configured prefixes within their respective quotas. The pricing page lists the published quantities and any scoped onboarding details.</p>
        <p>When a limit is reached, the service rejects the affected action with a plan-limit response rather than silently increasing the allowance. Review usage in the workspace and choose a plan that fits before launching a larger capture. <Link href="/pricing">See current plans and allowances</Link>.</p>
      </section>

      <section className="docs-detail" id="faq">
        <p className="eyebrow"><CircleHelp size={14}/> FAQ</p><h2>Frequently asked questions</h2>
        <div className="docs-faq">
          <details><summary>Does Bergscope delete files or change my Iceberg tables?</summary><p>No. The inspector is for read-only observation and evidence collection. It does not perform object deletion or table mutations.</p></details>
          <details><summary>Does the report prove that no object exists anywhere else?</summary><p>No. It describes observations within the selected scope, permissions, provider response, and capture time. Unobserved prefixes and inaccessible versions are outside that conclusion.</p></details>
          <details><summary>Do I need to send table rows to Bergscope?</summary><p>The documented review is metadata and object-state focused; table-row contents are not needed for the described evidence flow. Metadata and object paths can still be sensitive, so share only authorized inputs.</p></details>
          <details><summary>What is an offline bundle?</summary><p>It is a supported ZIP containing the metadata inputs used for an offline inspection. Create it with the Bergscope CLI and check the bundle limits and source guidance before uploading.</p></details>
          <details><summary>What does a valid report signature mean?</summary><p>It verifies that the artifact matches the signature and verification key. It does not independently certify source completeness, legal compliance, or deletion safety.</p></details>
          <details><summary>Can API keys start a live cloud scan?</summary><p>No. Current workspace keys support offline bundle submission and documented read operations. Live cloud scans and administration require an authenticated workspace administrator session.</p></details>
          <details><summary>What happens when a plan quota is reached?</summary><p>The restricted action is rejected with a plan-limit response. See the pricing page for current run, per-capture table, monitor, and scope allowances.</p></details>
          <details><summary>Can I delete an evidence run and its uploaded bundle?</summary><p>A workspace owner or administrator can permanently delete a completed or failed run from run history. This removes the stored bundle, report, and linked review, alert, and monitor-snapshot history. A limited usage or activity record may remain without the report, bundle, or run identifier. Deleting a customer scan does not refund its charged monthly allowance; Bergscope’s exact official synthetic sample bundles do not consume a run allowance. These records are deleted when the workspace is deleted. A published fingerprint receipt remains available for public verification, and downloaded copies cannot be recalled. Active runs must finish before they can be deleted.</p></details>
        </div>
      </section>

      <section className="docs-detail" id="troubleshooting">
        <p className="eyebrow">TROUBLESHOOTING</p><h2>Use the response and coverage details to find the next step.</h2>
        <p>The service readiness endpoint, <code>GET /health</code>, reports whether the configured database, Redis, and scheduled recovery worker are available. A <code>503</code> response includes a component state; if the worker is stale, check both the Celery worker and beat scheduler before retrying queued work. A healthy API process alone does not mean scans are being processed.</p>
        <div className="docs-endpoint-table" role="region" aria-label="Common API responses" tabIndex={0}><table><thead><tr><th>Response</th><th>Typical cause</th><th>Next step</th></tr></thead><tbody><tr><td><code>401 / 403</code></td><td>Missing, expired, invalid, or unauthorized workspace key.</td><td>Check key expiry, workspace ID, and membership; rotate a key if exposure is suspected.</td></tr><tr><td><code>402</code></td><td>Plan allowance reached.</td><td>Review usage and current plan limits before retrying.</td></tr><tr><td><code>413</code></td><td>Bundle exceeds compressed or expanded upload limit.</td><td>Reduce the bundle to the smallest supported scope and validate it locally.</td></tr><tr><td><code>415 / 422</code></td><td>Request is not a supported ZIP or the bundle failed validation.</td><td>Rebuild with the CLI and confirm required metadata and bundle structure.</td></tr></tbody></table></div>
        <p>For a source permission failure, compare the requested prefix and provider policy, then review the run’s coverage information. Share run identifiers and sanitized diagnostics with support; do not include secrets or customer row data. <Link href="/contact">Contact Bergscope support</Link>.</p>
      </section>

      <section className="docs-detail" id="cli-reference">
        <p className="eyebrow">CLI REFERENCE</p><h2>Acquire a scoped capture and replay it locally.</h2>
        <p>The Bergscope CLI supports sample generation, offline analysis, and read-only capture from AWS S3 or an explicitly configured S3-compatible endpoint. It can use AWS Glue to enumerate table roots when supplied a catalog and namespace. The CLI does not delete files or mutate tables.</p>
        <p>The CLI is currently installed from the public source repository; a PyPI release is not yet available. Use Python 3.11 or newer:</p>
        <pre><code>python -m pip install "git+https://github.com/lakhyach/bergscope.git"</code></pre>
        <p>Use the <a href="https://github.com/lakhyach/bergscope/tree/main/cli" target="_blank" rel="noreferrer">CLI guide and source</a> for exact command options. Keep credentials in your provider profile or workload identity, scope them narrowly, and validate the generated bundle before uploading it.</p>
      </section>
    </main>

    <aside className="docs-toc" aria-label="On this page"><strong>ON THIS PAGE</strong><a href="#overview">Overview</a><a href="#iceberg-graph">How Iceberg works</a><a href="#chapter-evidence-model">Evidence model</a><a href="#architecture-diagram">Architecture</a><a href="#capture-lifecycle">Capture lifecycle</a><a href="#chapter-storage-review">Storage and retention</a><a href="#chapter-inspection">Inspection workflow</a><a href="#source-requirements">Connect sources</a><a href="#preflight">Connection preflight</a><a href="#chapter-workpapers">Signed workpapers</a><a href="#verify-reports">Verification</a><a href="#chapter-api-integration">API integration</a><a href="#plan-allowances">Plan allowances</a><a href="#faq">FAQ</a><a href="#troubleshooting">Troubleshooting</a><a href="#limits">Scope and limitations</a></aside>
  </div>;
}
