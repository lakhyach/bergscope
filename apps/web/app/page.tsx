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
import { BergscopeMark } from "@/components/brand-mark";

export const metadata: Metadata = { alternates: { canonical: "/" } };

function ProductShot({ src, alt, className = "", active = "findings" }: { src: string; alt: string; className?: string; active?: "findings" | "lineage" | "deletion" }) {
  const rail = [
    { id: "findings", icon: ScanSearch },
    { id: "lineage", icon: GitBranch },
    { id: "deletion", icon: ShieldCheck },
    { id: "signature", icon: Fingerprint },
  ];
  return <div className={`product-shot ${className}`}><aside className="product-shot-rail" aria-hidden="true"><span className="rail-brand"><BergscopeMark className="product-brand-mark"/></span>{rail.map(({id, icon: Icon}) => <span key={id} className={active === id ? "rail-active" : ""}><Icon/></span>)}</aside><Image src={src} alt={alt} fill sizes="(max-width: 780px) 100vw, 56vw" preload={className.includes("hero-product-shot")} /></div>;
}

function EcosystemMark({ icon, title }: { icon: { title: string; path: string }; title: string }) {
  return <span className="ecosystem-brand" aria-label={title} title={title}><svg viewBox="0 0 24 24" aria-hidden="true"><path d={icon.path}/></svg><span>{title}</span></span>;
}

function RoadmapSection() {
  return <section id="roadmap" className="roadmap-section">
    <div className="shell">
      <div className="section-head section-head-single"><div><p className="eyebrow"><Sparkles size={14}/> COMING IN FUTURE RELEASES</p><h2>Designed to grow with your lakehouse.</h2></div></div>
      <p className="section-note">Roadmap themes for design-partner validation. Scope and timing are not committed.</p>
      <div className="roadmap-grid">
        <article><span>01</span><div><h3>Catalog breadth</h3><p>Connect additional catalog backends while retaining one evidence model.</p></div><small>CONNECTIVITY</small></article>
        <article><span>02</span><div><h3>Storage coverage</h3><p>Extend version-aware inspection across more S3-compatible and cloud stores.</p></div><small>OBSERVABILITY</small></article>
        <article><span>03</span><div><h3>Lifecycle context</h3><p>Explain pending transitions and lifecycle rules in the observation boundary.</p></div><small>RETENTION</small></article>
        <article><span>04</span><div><h3>Recurring drift history</h3><p>Compare scoped captures and surface changes across monitored tables.</p></div><small>MONITORING</small></article>
        <article><span>05</span><div><h3>Governed review</h3><p>Add approval and review controls around evidence and remediation decisions.</p></div><small>CONTROL PLANE</small></article>
        <article><span>06</span><div><h3>Enterprise evidence exports</h3><p>Support organization-wide retention, export, and auditor collaboration needs.</p></div><small>ASSURANCE</small></article>
      </div>
    </div>
  </section>;
}

export default function Home({ productPage = false }: { productPage?: boolean }) {
  return <>
    <section id="product" className="hero shell">
      <div className="hero-copy">
        <div className="eyebrow"><span className="status-dot"/> {productPage ? "ICEBERG STORAGE EVIDENCE PLATFORM" : "ICEBERG STORAGE ACCOUNTABILITY"}</div>
        <h1>{productPage ? <>Trace every Iceberg file.<br/><em>Prove what remains.</em></> : <>Find hidden storage.<br/> <em>Prove what was deleted.</em></>}</h1>
        <p>{productPage ? "Reconcile catalog metadata with live and retained object versions. Identify potential recovery candidates and produce bounded, replayable deletion evidence." : "Trace orphan files and hidden S3 versions back to Iceberg metadata. Estimate potentially recoverable storage spend and give reviewers signed, replayable evidence."}</p>
        <div className="hero-actions">
          <Link className="button solid" href="/workspace/signup">Create a workspace <ArrowRight size={17}/></Link>
          <Link className="button plain" href="/reports/polaris">Explore a sample report <ArrowRight size={17}/></Link>
        </div>
        <div className="hero-proof-grid" aria-label="Bergscope evidence characteristics">
          <div><ShieldCheck/><span><strong>Read-only inspection</strong><small>Scoped metadata</small></span></div>
          <div><HardDrive/><span><strong>Version aware</strong><small>Live and retained objects</small></span></div>
          <div><Fingerprint/><span><strong>Replayable evidence</strong><small>SHA-256 workpapers</small></span></div>
        </div>
      </div>
      <ProductShot src={productPage ? "/product/catalog-lineage.png" : "/product/storage-scan.png"} className="hero-product-shot" active={productPage ? "lineage" : "findings"} alt={productPage ? "Bergscope file lineage view tracing Iceberg snapshots through manifests to object files" : "Bergscope scan results showing measured recoverable Iceberg storage, object findings, and report fingerprint"} />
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
          <article className="architecture-highlight"><div><b>Continuous evidence operations</b><span>planned for 3.0</span></div><small>Cross-catalog drift history · governed review · expanded audit exports</small></article>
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
      <div className="shell"><div className="section-head section-head-single"><div><p className="eyebrow">IN THE PRODUCT</p><h2>Inspect the real output before connecting a cloud account.</h2></div></div><p className="section-note">Every view below comes from Bergscope’s working synthetic scan: reconciled object findings, file-level lineage, and deletion checks.</p>
        <div className="product-gallery"><article><ProductShot src="/product/storage-scan.png" active="findings" alt="Storage findings and cost recovery from a live synthetic scan"/><h3>Storage findings</h3><p>Measured object versions, eligible storage, and a signed report fingerprint.</p></article><article><ProductShot src="/product/catalog-lineage.png" active="lineage" alt="File-level lineage from Iceberg metadata through manifests to data files"/><h3>File-level lineage</h3><p>Follow table snapshots to manifest lists, manifests, and individual data files.</p></article><article><ProductShot src="/product/deletion-proof.png" active="deletion" alt="Deletion proof checks and observation reasons from a live scan"/><h3>Deletion workpaper</h3><p>Review target-level classifications and the evidence behind each result.</p></article></div>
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
        <div className="included-grid">
          <article><span className="feature-icon"><Boxes/></span><div><h3>File-level lineage</h3><p>Trace candidate data and delete files through metadata and retained snapshots.</p></div></article>
          <article><span className="feature-icon"><ScanSearch/></span><div><h3>Storage recovery estimates</h3><p>Separate eligible bytes from reachable, unpriced, or inconclusive objects.</p></div></article>
          <article><span className="feature-icon"><ShieldCheck/></span><div><h3>Deletion workpapers</h3><p>Classify checks as verified purged, retained or leaked, and inconclusive.</p></div></article>
          <article><span className="feature-icon"><Fingerprint/></span><div><h3>Replayable signatures</h3><p>Export a canonical report with SHA-256 fingerprint and Ed25519 signature.</p></div></article>
          <article><span className="feature-icon"><Braces/></span><div><h3>Offline-first inspection</h3><p>Use the read-only CLI and metadata bundle when IAM review takes time.</p></div></article>
          <article><span className="feature-icon"><Workflow/></span><div><h3>Workspace monitoring</h3><p>Keep scoped captures, team access, API keys, and policy drift in one place.</p></div></article>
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

    <section id="pricing" className="pricing-section">
      <div className="shell">
        <div className="section-head section-head-single"><div><p className="eyebrow">DESIGN-PARTNER PRICING</p><h2>Start with one prefix.</h2></div></div>
        <p className="section-note">Try the sandbox and offline Inspector first. Design partners can start at $299/month; standard plans scale with monitored scope and evidence runs. Prices are listed in USD; your hosted checkout shows the converted amount and applicable taxes before payment.</p>
        <div className="pricing-grid">
          <article><h3>Design Partner</h3><p className="price">$299 <small>/ month</small></p><p>Founding design-partner subscription for one Iceberg scope: up to 10 read-only evidence runs per month, 25 tables per capture, and 2 scheduled monitors. Includes onboarding feedback sessions during MVP development; scope is validated jointly.</p><Link className="button outline-button" href="/workspace/signup?plan=design_partner">Join the design-partner pilot <ArrowRight size={16}/></Link></article>
          <article><h3>Platform</h3><p className="price">$499 <small>/ month</small></p><p>Up to 30 Iceberg evidence runs per month, 100 tables per capture, and 10 scheduled monitors. Includes read-only storage reconciliation and replayable deletion workpapers.</p><Link className="button outline-button" href="/workspace/signup?plan=platform">Open a workspace <ArrowRight size={16}/></Link></article>
          <article><h3>Enterprise</h3><p className="price">$1,499 <small>/ month</small></p><p>Up to 150 evidence runs per month, 500 tables per capture, and 50 scheduled monitors, with scoped catalog onboarding review and enterprise support.</p><Link className="button outline-button" href="/workspace/signup?plan=enterprise">Explore Enterprise <ArrowRight size={16}/></Link></article>
        </div>
      </div>
    </section>

    <section className="closing-cta">
      <div className="shell closing-cta-inner"><div><p className="eyebrow"><span className="status-dot"/> START WITH A SAFE DEMO</p><h2>Know what stayed behind.</h2><p>Run a scan, inspect its lineage, and give your team an evidence packet they can replay.</p></div><div className="closing-actions"><SandboxTrigger/><Link href="/trust" className="button outline-button">Read security notes <ArrowUpRight size={16}/></Link></div></div>
    </section>
  </>;
}
