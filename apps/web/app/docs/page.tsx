import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, BookOpen, Boxes, CheckCircle2, CloudOff, Download, FileCheck2, Fingerprint, HardDrive, LockKeyhole, Upload } from "lucide-react";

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
      <Link className="docs-version" href="/docs"><BookOpen size={16}/> Bergscope docs <span>Current</span></Link>
      <strong>GETTING STARTED</strong>
      <a href="#evidence-model">Evidence model</a><a href="#storage-review">Storage review</a><a href="#inspection">Inspection workflow</a><a href="#workpapers">Workpapers</a><a href="#chapter-api-integration">API integration</a>
      <strong>REFERENCE</strong>
      <a href="#reading-a-result">Reading a result</a><a href="#limits">Scope and limitations</a>
      <Link href="/trust">Security boundary</Link><Link href="/guides/iceberg-orphan-files">Orphan-file guide</Link><Link href="/guides/iceberg-snapshot-retention">Snapshot retention</Link><Link href="/contact">Get help</Link>
      <strong>PRODUCT &amp; TOOLS</strong>
      <Link href="/product">Product overview</Link><Link href="/#architecture">Reference architecture</Link><Link href="/#solutions">Solutions</Link><Link href="/calculator">Storage cost calculator</Link><Link href="/reports/polaris">Sample audit report</Link><Link href="/verify">Report verifier</Link><Link href="/workspace">Workspace</Link>
      <strong>LEARN &amp; TRUST</strong>
      <Link href="/blog">Field notes</Link><Link href="/events">Events &amp; office hours</Link><Link href="/about">About Bergscope</Link><Link href="/trust">Security boundary</Link>
      <Link href="/privacy">Privacy</Link><Link href="/cookies">Cookies &amp; analytics</Link><Link href="/terms">Terms</Link><Link href="/refund-policy">Refunds &amp; cancellation</Link><Link href="/grievance">Grievance redressal</Link><Link href="/contact">Contact</Link>
    </aside>

    <main className="docs-main">
      <div className="docs-breadcrumb">Documentation <span>›</span> Overview</div>
      <p className="eyebrow"><BookOpen size={15}/> BERGSCOPE DOCUMENTATION</p>
      <h1>Start with the evidence boundary.</h1>
      <p className="docs-lede">Bergscope follows declared Iceberg references and compares them with object versions observed in a selected storage scope. The result is a reviewable workpaper that describes its inputs, coverage, findings, and limits.</p>
      <div className="docs-callout"><LockKeyhole size={17}/><p><strong>Read-only by design.</strong> The Inspector reads metadata and lists object state within the permissions and prefix you configure. It does not delete storage objects or copy table-row contents into a workpaper.</p></div>

      <section className="docs-card-grid" aria-label="Documentation chapters">{chapters.map(({id,n,icon:Icon,title,text})=><a className="docs-card" id={id} href={`#chapter-${id}`} key={id}>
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
          <article><Download size={19}/><h3>Upload an offline bundle</h3><p>Prepare a supported metadata-only ZIP with the files required by the Inspector. Upload only material you are authorized to share; object paths and metadata may be sensitive even when row data is absent.</p><Link href="/workspace">Open workspace <ArrowRight size={14}/></Link></article>
          <article><CheckCircle2 size={19}/><h3>Configure a live read-only scope</h3><p>Use a dedicated least-privilege identity and a literal bucket prefix. Review the generated scope and permission requirements with your storage owner before starting a scan.</p><Link href="/trust">Review the security boundary <ArrowRight size={14}/></Link></article>
        </div>
      </section>

      <section className="docs-detail" id="chapter-workpapers">
        <p className="eyebrow">04 · EXPORT AND VERIFY</p><h2>Preserve the report and check what it proves.</h2>
        <p>Completed reports can be exported as canonical JSON, human-readable HTML, or PDF. The JSON envelope includes a report fingerprint and signature. Use the public verifier to check the signature against Bergscope’s published verification key and confirm whether the artifact has changed since signing.</p>
        <ol><li>Keep the original JSON artifact when independent verification matters.</li><li>Open <Link href="/verify">Report verifier</Link> and provide the file or fingerprint.</li><li>Confirm the validity result, key identity, and report scope before relying on the workpaper.</li></ol>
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
        <p>Workspace administrators can create and revoke bearer API keys in <strong>Workspace → Settings → API keys</strong>. New keys expire after a selected 30, 90, or 365 days (90 days by default); the workspace shows each key’s expiry and most recent use. The raw key is shown once; Bergscope stores only its digest. Keys are scoped to one workspace and use the same plan allowances as workspace scans. Keys created before expiration controls were added remain non-expiring until revoked.</p>
        <div className="docs-callout"><LockKeyhole size={17}/><p><strong>Keep API keys on your server.</strong> Do not embed them in browser JavaScript, mobile apps, public repositories, or support messages. Use HTTPS and revoke a key immediately if it may have been exposed.</p></div>
        <h3>Submit an offline metadata bundle</h3>
        <p>Send the ZIP bytes directly to the API. The upload is queued and returns a run ID with HTTP 202; poll the run endpoint until it completes, then fetch or export its report.</p>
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
        <p>Keys can also read workspace monitors and alerts. Creating or revoking keys, inviting/removing members, starting live cloud scans, changing monitors, and managing billing require an authenticated workspace administrator session. Current keys have workspace-level read and offline-bundle permissions; they do not yet support custom scopes or per-key usage counts. Do not use them as interactive browser credentials. For routine rotation, create and verify a replacement key before revoking the old one.</p>
        <p>For command-line capture and local verification workflows, see the <a href="https://github.com/lakhyach/bergscope/tree/main/cli" target="_blank" rel="noreferrer">open-source Bergscope CLI</a>. Contact <Link href="/contact">Bergscope</Link> if an integration needs an endpoint or permission not listed here.</p>
      </section>

      <section className="docs-detail" id="limits">
        <p className="eyebrow">SCOPE AND LIMITATIONS</p><h2>Inspection is evidence for a decision, not the decision itself.</h2>
        <p>Bergscope currently focuses on Apache Iceberg metadata and observed object-storage versions. It does not execute object deletion, replace your catalog or lifecycle controls, provide legal advice, or certify compliance. Results depend on the source data, requested prefix, provider response, permissions, and capture time.</p>
        <p>Never place AWS secrets, access tokens, or table-row data in a bundle or support message. Use a short-lived or revocable read-only credential for a live review, and follow your organization’s approval process.</p>
      </section>
    </main>

    <aside className="docs-toc" aria-label="On this page"><strong>ON THIS PAGE</strong><a href="#evidence-model">Evidence model</a><a href="#storage-review">Storage and retention</a><a href="#inspection">Inspection workflow</a><a href="#workpapers">Signed workpapers</a><a href="#chapter-api-integration">API integration</a><a href="#reading-a-result">Reading a result</a><a href="#limits">Scope and limitations</a></aside>
  </div>;
}
