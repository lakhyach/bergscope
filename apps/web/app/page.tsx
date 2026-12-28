import Link from "next/link";
import Image from "next/image";
import type { Metadata } from "next";
import { siApacheavro, siApachespark, siApacheflink, siMinio } from "simple-icons";
import {
  ArrowRight, ArrowUpRight, Boxes, Braces, Database,
  Fingerprint, GitBranch, HardDrive, Layers3, LockKeyhole,
  ScanSearch, ShieldCheck, Sparkles, Workflow, Cloud,
} from "lucide-react";
import { Sandbox, SandboxTrigger } from "@/components/sandbox";
import { Solutions } from "@/components/solutions";
import { WorkspaceEntryLink } from "@/components/workspace-entry-link";

export const metadata: Metadata = { alternates: { canonical: "/" } };

function ProductShot({ src, alt, className = "" }: { src: string; alt: string; className?: string; active?: "findings" | "lineage" | "deletion" }) {
  return <div className={`product-shot dashboard-shot ${className}`}><Image src={src} alt={alt} fill sizes="(max-width: 780px) 100vw, 56vw" preload={className.includes("hero-product-shot")} /></div>;
}

function EcosystemMark({ icon, title }: { icon: { title: string; path: string }; title: string }) {
  return <span className="ecosystem-brand" aria-label={title} title={title}><svg viewBox="0 0 24 24" aria-hidden="true"><path d={icon.path}/></svg><span>{title}</span></span>;
}

function RoadmapSection() {
  return <section id="roadmap" className="roadmap-section">
    <div className="shell">
      <div className="section-head section-head-single"><div><p className="eyebrow"><Sparkles size={14}/> WHAT WE’RE EXPLORING NEXT</p><h2>Designed to grow with your lakehouse.</h2></div></div>
      <p className="section-note">Bergscope 2.0 already includes comparable monitor history, grouped recurring incidents, read-only connection preflight, governed review, and signed review packets. Beyond those shipped workflows, we’re validating the next directions with customers; scope and timing are not committed.</p>
      <div className="roadmap-grid">
        <article><span>01</span><div><h3>More catalog backends</h3><p>Validate additional catalog connectors while preserving a clear evidence boundary.</p></div><small>CONNECTIVITY</small></article>
        <article><span>02</span><div><h3>Broader storage coverage</h3><p>Extend version-aware inspection to more object stores after provider conformance testing.</p></div><small>OBSERVABILITY</small></article>
        <article><span>03</span><div><h3>Lifecycle evidence replay</h3><p>Carry sanitized provider settings into signed live reports, then expand rule and processing coverage through provider conformance tests.</p></div><small>RETENTION</small></article>
        <article><span>04</span><div><h3>Cross-scope drift analysis</h3><p>Build on today’s comparable monitor history to compare larger, explicitly matched evidence scopes.</p></div><small>MONITORING</small></article>
        <article><span>05</span><div><h3>Expanded review controls</h3><p>Build on fingerprint-linked review cases with customer-defined retention and approval policies.</p></div><small>CONTROL PLANE</small></article>
        <article><span>06</span><div><h3>Evidence delivery integrations</h3><p>Explore organization-wide retention and auditor handoff through customer-approved systems.</p></div><small>ASSURANCE</small></article>
      </div>
    </div>
  </section>;
}

export default function Home({ productPage = false }: { productPage?: boolean }) {
  return <>
    <section id="product" className="hero shell">
      <div className="hero-copy">
        <div className="eyebrow"><span className="status-dot"/> {productPage ? "BERGSCOPE INSPECTOR 2.0" : "ICEBERG STORAGE ACCOUNTABILITY"}</div>
        <h1>{productPage ? <>The evidence layer for Iceberg storage you run in production today.</> : <>Find hidden storage. Prove what was deleted.</>}</h1>
        <p>{productPage ? "Reconcile Iceberg’s declared file references with observable object versions. Find reviewable recovery candidates and produce scope-bounded evidence without changing your tables or deleting storage." : "Trace orphan files and hidden S3 versions back to Iceberg metadata. Estimate potentially recoverable storage spend and give reviewers signed, replayable evidence."}</p>
        <div className="hero-actions">
          <WorkspaceEntryLink/>
          <Link className="button plain" href="/reports/polaris">Explore a sample report <ArrowRight size={17}/></Link>
        </div>
        <div className="hero-proof-grid" aria-label="Bergscope evidence characteristics">
          <div><ShieldCheck/><span><strong>Read-only inspection</strong><small>Scoped metadata</small></span></div>
          <div><HardDrive/><span><strong>Version aware</strong><small>Live and retained objects</small></span></div>
          <div><Fingerprint/><span><strong>Replayable evidence</strong><small>SHA-256 workpapers</small></span></div>
        </div>
      </div>
      <ProductShot src={productPage ? "/product/workspace-storage-map.webp" : "/product/workspace-overview.webp"} className="hero-product-shot" alt={productPage ? "Expanded Bergscope storage map with synthetic evidence" : "Bergscope workspace overview showing synthetic storage evidence and recovery estimates"} />
    </section>

    {!productPage && <section className="ecosystem-section" aria-label="Supported ecosystem">
      <div className="ecosystem-inner"><p>BUILT FOR THE ICEBERG ECOSYSTEM</p><div className="ecosystem-logos"><span className="ecosystem-brand ecosystem-iceberg" title="Apache Iceberg"><Image src="/ecosystem/apache-iceberg.svg" alt="Apache Iceberg" width={132} height={36} unoptimized/></span><EcosystemMark icon={siApacheavro} title="Apache Avro"/><EcosystemMark icon={siApachespark} title="Apache Spark"/><EcosystemMark icon={siApacheflink} title="Apache Flink"/><span className="ecosystem-brand ecosystem-s3" title="Amazon S3"><Image src="/ecosystem/amazon-s3.svg" alt="Amazon S3" width={34} height={34} unoptimized/><span>Amazon S3</span></span><EcosystemMark icon={siMinio} title="MinIO"/></div><small>Marks belong to their respective owners.</small></div>
    </section>}

    {!productPage && <RoadmapSection/>}

    <section id="architecture" className="architecture-section">
      <div className="architecture-shell">
        <div className="section-head"><div><p className="eyebrow">REFERENCE ARCHITECTURE</p><h2>One evidence path from catalog metadata to retained bytes.</h2></div></div>
        <p className="section-note">Follow Iceberg’s declared references, reconcile them with observable object versions, and preserve the limits of every conclusion.</p>
        <p className="architecture-band-label">CONSUMERS</p>
        <div className="architecture-consumers"><article><b>Data platforms</b><small>Iceberg · Spark · Flink</small></article><article><b>FinOps teams</b><small>Storage recovery · cost</small></article><article><b>Security &amp; privacy</b><small>Retention · deletion</small></article><article><b>Auditors</b><small>Evidence · replay</small></article></div>
        <div className="architecture-platform"><span className="architecture-brand-tag">BERGSCOPE</span>
          <article className="architecture-api"><b>Read-only API &amp; Inspector</b><small>Scoped scan · metadata bundle · signed evidence report</small></article>
          <article className="architecture-highlight"><div><b>Workspace evidence operations</b><span>available in 2.0</span></div><small>Comparable monitor history · grouped recurring incidents · read-only preflight · fingerprint-linked review · signed review packets</small></article>
          <div className="architecture-engine"><b>Evidence engine</b><small>Apache Iceberg metadata graph and observed storage state</small><div><article><GitBranch/><b>Snapshot graph</b><small>Metadata · manifests · delete files</small></article><article><HardDrive/><b>Version inventory</b><small>Live · noncurrent · delete markers</small></article><article><ShieldCheck/><b>Deletion checks</b><small>Reachability · permission boundary</small></article><article><Fingerprint/><b>Signed workpapers</b><small>Canonical JSON · SHA-256 · replay</small></article></div></div>
        </div>
        <p className="architecture-band-label source-label">SOURCES · REGISTERED IN PLACE, NO ROW DATA COPIED</p>
        <div className="architecture-sources"><span><Database/>Iceberg metadata</span><span><Cloud/>AWS Glue</span><span><HardDrive/>S3 objects &amp; versions</span><span><Cloud/>MinIO</span><span><Braces/>Offline CLI bundle</span><span><Layers3/>Manifest graph</span></div>
      </div>
    </section>

    <section id="solutions" className="solutions-section">
      <div className="shell">
        <div className="section-head section-head-single"><div><p className="eyebrow">SOLUTIONS</p><h2>Three costly questions. One observed evidence plane.</h2></div></div>
        <p className="section-note">Start with a storage recovery review, prove a bounded deletion, or give platform teams a recurring view of catalog and storage drift.</p>
        <Solutions />
      </div>
    </section>

    <section id="in-product" className="in-product-section">
      <div className="shell"><div className="section-head section-head-single"><div><p className="eyebrow">IN THE PRODUCT</p><h2>Explore the workspace before connecting a cloud account.</h2></div></div><p className="section-note">Explore the workspace screens for evidence collection, monitoring, review, and administration.</p>
        <div className="product-gallery">
          {[
            ["overview", "Workspace overview", "Review observed storage and evidence status."],
            ["storage-map", "Storage map", "Explore the expanded storage schematic."],
            ["evidence-summary", "Evidence summary", "Review findings for the latest completed run."],
            ["runs", "Evidence runs", "Upload metadata bundles and inspect run history."],
            ["monitor", "Catalog monitors", "Configure read-only scopes and scheduled checks."],
            ["alerts", "Alerts", "Review monitor incidents and delivery history."],
            ["reports", "Reports", "Compare signed evidence and review decisions."],
            ["keys", "API keys", "Manage scoped integration keys."],
            ["team", "Team", "Manage workspace membership."],
            ["billing", "Billing", "Review subscription allowances."],
            ["settings", "Settings", "Manage workspace preferences."]
          ].map(([id, title, description]) => <article key={id}>
            <ProductShot src={`/product/workspace-${id}.webp`} alt={`Bergscope ${title} workspace screen with example data`}/>
            <h3>{title}</h3><p>{description}</p>
          </article>)}
        </div>
        <p className="sandbox-caption">Workspace screens use synthetic example data. Available actions depend on your role and plan.</p>
      </div>
    </section>

    <section id="sandbox" className="lab-section">
      <div className="shell">
        <div className="section-head section-head-single"><div><p className="eyebrow">TRY IT WITHOUT CLOUD ACCESS</p><h2>Inspect a working analysis on a safe, synthetic lakehouse.</h2></div></div>
        <p className="section-note">Choose a reproduced delete-manifest leak, a versioning retention trap, or a clean deletion. Inspect file lineage and download the signed report.</p>
        <Sandbox listenForTrigger/>
        <p className="sandbox-caption"><LockKeyhole size={14}/> The public sandbox uses synthetic metadata and object versions. No account or cloud credentials required.</p>
      </div>
    </section>

    <section id="included" className="included-section">
      <div className="shell">
        <div className="section-head section-head-single"><div><p className="eyebrow">WHAT YOU GET WITH BERGSCOPE</p><h2>Evidence your platform and audit teams can both use.</h2></div></div>
        <p className="section-note">One bounded observation, presented as an engineering finding and a reviewable workpaper.</p>
        <h3 className="product-definition-title">What is Bergscope?</h3>
        <p className="product-definition">Bergscope is read-only storage-accountability software for teams operating Apache Iceberg on object storage. It follows file references in table metadata, snapshots, and manifests, then compares them with the objects and versions visible within the scan’s permissions and capture window. This helps platform, FinOps, security, and audit teams investigate candidate orphan files, retained noncurrent S3 versions, and deletion checks that need follow-up. Teams can submit a metadata bundle produced locally or configure a scoped online inventory. Bergscope exports signed, replayable workpapers so reviewers can inspect findings and their limits. For versioned Amazon S3 scopes, a review can include current and noncurrent object versions and delete markers, subject to granted permissions. It does not read table rows, delete or restore customer objects, or guarantee that a candidate is safe to remove; storage owners verify any proposed action against their own policies and complete inventory.</p>
        <div className="included-grid">
          <article><span className="feature-icon"><Boxes/></span><div><h3>File-level lineage</h3><p>Trace candidate data and delete files through metadata and retained snapshots.</p></div></article>
          <article><span className="feature-icon"><ScanSearch/></span><div><h3>Storage recovery estimates</h3><p>Separate eligible bytes from reachable, unpriced, or inconclusive objects.</p></div></article>
          <article><span className="feature-icon"><ShieldCheck/></span><div><h3>Deletion workpapers</h3><p>Classify checks as verified purged, retained or leaked, and inconclusive.</p></div></article>
          <article><span className="feature-icon"><Fingerprint/></span><div><h3>Replayable signatures</h3><p>Export a canonical report with SHA-256 fingerprint and Ed25519 signature.</p></div></article>
          <article><span className="feature-icon"><Braces/></span><div><h3>Offline-first inspection</h3><p>Use the read-only CLI and metadata bundle when IAM review takes time.</p></div></article>
          <article><span className="feature-icon"><Workflow/></span><div><h3>Workspace monitoring</h3><p>Track comparable captures and group recurring findings into incidents without losing each run’s evidence.</p></div></article>
        </div>
      </div>
    </section>

    <section className="guides-section">
      <div className="shell">
        <div className="section-head section-head-single"><div><p className="eyebrow">ICEBERG FIELD NOTES</p><h2>Practical guides for storage and retention reviews.</h2></div></div>
        <p className="section-note">Start with the metadata rules and cleanup cautions behind a careful Iceberg storage audit.</p>
        <div className="guide-cards">
          <Link href="/guides/iceberg-orphan-files"><span>OPERATIONS · ORPHAN FILES</span><h3>How to investigate Apache Iceberg orphan files safely</h3><p>Reachability, failed writes, S3 versions, and cleanup guardrails.</p><ArrowRight size={17}/></Link>
          <Link href="/guides/iceberg-snapshot-retention"><span>RETENTION · SNAPSHOTS</span><h3>Iceberg snapshot expiration and retained object versions</h3><p>Time travel, rollback, noncurrent bytes, and deletion evidence.</p><ArrowRight size={17}/></Link>
        </div>
      </div>
    </section>

    {productPage && <RoadmapSection/>}

    <section className="closing-cta">
      <div className="shell closing-cta-inner"><div><p className="eyebrow"><span className="status-dot"/> START WITH A SAFE DEMO</p><h2>Know what stayed behind.</h2><p>Run a scan, inspect its lineage, and give your team an evidence packet they can replay.</p></div><div className="closing-actions"><SandboxTrigger/><Link href="/trust" className="button outline-button">Read security notes <ArrowUpRight size={16}/></Link></div></div>
    </section>
  </>;
}
