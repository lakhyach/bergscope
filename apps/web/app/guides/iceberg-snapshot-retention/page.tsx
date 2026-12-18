import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, ShieldCheck } from "lucide-react";

export const metadata: Metadata = {
  title: "Iceberg snapshot retention and S3 storage versions",
  description: "Plan Apache Iceberg snapshot expiration carefully. Learn how time travel, rollback, orphan cleanup, and S3 noncurrent versions affect retention reviews.",
  alternates: { canonical: "/guides/iceberg-snapshot-retention" },
  openGraph: { title: "Iceberg snapshot retention and S3 storage versions", description: "A practical guide to Iceberg snapshot expiration, time travel, and versioned object storage.", url: "/guides/iceberg-snapshot-retention", images: ["/og/product"] },
};

export default function Page() {
  return <article className="shell inner-page guide-page">
    <header className="utility-heading"><div><p className="eyebrow">ICEBERG OPERATIONS GUIDE</p><h1>Iceberg snapshot retention <em>and storage cleanup</em></h1><p className="page-intro">How snapshot history, time travel, orphan cleanup, and noncurrent object versions fit together in a retention review.</p></div></header>
    <div className="guide-content">
      <p>Apache Iceberg creates snapshots as tables change. Snapshots support time-travel queries and rollback, so removing them is an operational decision that affects which historical table states remain queryable.</p>
      <h2>What does Iceberg snapshot expiration do?</h2>
      <p>Snapshot expiration removes eligible older snapshots from table metadata. Iceberg’s maintenance documentation explains that files are not deleted while they are still needed by snapshots retained for time travel or rollback. Table owners should set an age threshold and a minimum retained snapshot count that match their recovery and audit needs.</p>
      <h2>Does expiring snapshots immediately remove every stored byte?</h2>
      <p>No. File cleanup depends on the table operation, catalog and storage behavior, and whether a file remains reachable elsewhere. Orphaned files can require a separate orphan-file cleanup process. In a versioned bucket, deleting a key may create a delete marker while older versions remain stored; table snapshot expiration and object-version lifecycle are related but distinct controls.</p>
      <h2>What should a retention review record?</h2>
      <ul><li>Table and namespace, catalog, storage prefix, and capture time.</li><li>Snapshot IDs, timestamps, references, and retention policy inputs that were actually observable.</li><li>Current and noncurrent object versions and delete markers visible to the scoped role.</li><li>Lifecycle rules, pending transitions, permission gaps, and any metadata that could not be read.</li><li>Which conclusions are verified, retained, or inconclusive, plus the exact limits of coverage.</li></ul>
      <h2>How to verify an Iceberg deletion request</h2>
      <p>Define the table, partition or time window first. Reconcile declared metadata references against observed object versions, then classify each target with the relevant observation boundary. A successful request, a delete marker, and proof of physical removal are different facts; preserve that distinction in the workpaper.</p>
      <aside className="trust-boundary"><span><ShieldCheck size={17}/></span><div><strong>Preserve the evidence boundary.</strong><p>Bergscope supports read-only review and signed reports. It does not change snapshot retention, run object lifecycle policies, or certify a complete purge beyond the observed scope.</p></div></aside>
      <p>For orphan-file risks, see <Link href="/guides/iceberg-orphan-files">the Iceberg orphan-file review guide</Link> and <Link href="/guides/s3-delete-markers">the S3 delete-marker guide</Link>. To try the workflow with synthetic inputs, open the <Link href="/#sandbox">Bergscope sandbox</Link>.</p>
      <p className="guide-sources">Primary references: <a href="https://iceberg.apache.org/docs/latest/maintenance/" target="_blank" rel="noreferrer">Apache Iceberg maintenance documentation <ArrowUpRight size={13}/></a> · <a href="https://iceberg.apache.org/docs/latest/configuration/" target="_blank" rel="noreferrer">Iceberg table configuration <ArrowUpRight size={13}/></a></p>
    </div>
  </article>;
}
