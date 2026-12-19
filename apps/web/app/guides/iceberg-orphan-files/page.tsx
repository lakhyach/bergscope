import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, ShieldCheck } from "lucide-react";

export const metadata: Metadata = {
  title: "Apache Iceberg orphan files: detection and safe cleanup",
  description: "Understand Iceberg orphan files, snapshot references, S3 object versions, and the checks to make before cleanup. Includes a read-only evidence workflow.",
  alternates: { canonical: "/guides/iceberg-orphan-files" },
  openGraph: { title: "Apache Iceberg orphan files: detection and safe cleanup", description: "A practical guide to Iceberg reachability, orphan-file review, S3 versions, and bounded deletion evidence.", url: "/guides/iceberg-orphan-files", images: ["/og/product"] },
};

export default function Page() {
  return <article className="shell inner-page guide-page">
    <header className="utility-heading"><div><p className="eyebrow">ICEBERG OPERATIONS GUIDE</p><h1>Apache Iceberg orphan files: <em>what to check before cleanup</em></h1><p className="page-intro">A careful workflow for investigating objects that appear outside the active metadata graph, including versioned S3 buckets.</p></div></header>
    <div className="guide-content">
      <p>Iceberg tracks table files through metadata JSON, snapshots, manifest lists, and manifests. An object that is not referenced by the table metadata may be a cleanup candidate, but “not referenced in this capture” is not by itself proof that deleting it is safe.</p>
      <h2>How do orphan files happen in Iceberg?</h2>
      <p>Failed or abandoned writes can leave files in a table location before a commit makes them reachable from table metadata. Old metadata files can also become untracked. Apache Iceberg’s maintenance guidance describes orphan-file removal and warns that a retention interval shorter than the expected duration of writes can remove in-flight files and corrupt a table.</p>
      <h2>Why does snapshot expiration not answer every storage question?</h2>
      <p>Expiring snapshots removes snapshots from table history; files are eligible for deletion only when no snapshot that remains available still requires them. Cleanup also interacts with rollback and time-travel expectations. Validate retention policy and active writers before changing it.</p>
      <h2>What changes when S3 bucket versioning is enabled?</h2>
      <p>Iceberg metadata describes table references, while S3 version listings describe stored object versions. A delete marker or a newer current version does not demonstrate that older noncurrent bytes were physically removed. Check both the key-level view and version inventory, and report which versions the credentials could observe.</p>
      <h2>A conservative orphan-file review</h2>
      <ol><li>Capture the declared table metadata and all known writers for the target prefix.</li><li>Build reachability from the current metadata and snapshots in scope; record missing or unreadable metadata.</li><li>Inventory object versions for the same prefix and compare exact object paths.</li><li>Apply a grace period that safely exceeds the maximum expected write duration; preserve rollback and time-travel requirements.</li><li>Review candidate objects and permissions with the table owner before any deletion.</li></ol>
      <h2>How does an evidence review fit with managed cleanup tools?</h2>
      <p>Some platforms already perform cleanup. For example, AWS Glue offers an orphan-file deletion optimizer that scans table metadata and data files, then deletes eligible objects. AWS also documents a shared-location edge case: if multiple Glue tables share an S3 location, one table’s optimizer can remove files still referenced by another table. Bergscope is designed as a read-only evidence layer for scoped review before or after such maintenance; it complements operational cleaners rather than replacing them.</p>
      <aside className="trust-boundary"><span><ShieldCheck size={17}/></span><div><strong>Observation is not authorization to delete.</strong><p>Bergscope reports candidates and evidence boundaries. It does not execute cleanup. A report only covers the input, scope, permissions, and observation time it records.</p></div></aside>
      <h2>Can Bergscope help investigate this?</h2>
      <p>Use the <Link href="/#sandbox">synthetic sandbox</Link> to inspect a sample orphan-file finding, or run the read-only Inspector against an approved scope. The <Link href="/reports/polaris">sample report</Link> shows how object findings and their evidence are presented.</p>
      <p className="guide-sources">Primary references: <a href="https://iceberg.apache.org/docs/latest/maintenance/" target="_blank" rel="noreferrer">Apache Iceberg maintenance documentation <ArrowUpRight size={13}/></a> · <a href="https://iceberg.apache.org/spec/" target="_blank" rel="noreferrer">Apache Iceberg specification <ArrowUpRight size={13}/></a> · <a href="https://docs.aws.amazon.com/glue/latest/dg/optimizer-notes.html" target="_blank" rel="noreferrer">AWS Glue optimizer limitations <ArrowUpRight size={13}/></a></p>
      <Link className="button outline-button" href="/guides/iceberg-snapshot-retention">Next: Iceberg snapshot retention <ArrowUpRight size={15}/></Link>{" "}
      <Link className="button outline-button" href="/guides/iceberg-storage-cost-investigation">Investigate storage costs <ArrowUpRight size={15}/></Link>
    </div>
  </article>;
}
