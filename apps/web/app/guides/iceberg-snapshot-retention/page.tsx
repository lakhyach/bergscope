import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, ShieldCheck } from "lucide-react";

export const metadata: Metadata = {
  title: "Iceberg snapshot expiration for streaming tables",
  description: "Plan Apache Iceberg snapshot expiration around streaming commits, rollback windows, orphan-file safety, metadata growth, and retained S3 versions.",
  alternates: { canonical: "/guides/iceberg-snapshot-retention" },
  openGraph: { title: "Iceberg snapshot expiration for streaming tables", description: "A practical review of streaming commits, Iceberg snapshot retention, orphan cleanup, and versioned object storage.", url: "/guides/iceberg-snapshot-retention", images: ["/og/product"] },
};

export default function Page() {
  return <article className="shell inner-page guide-page">
    <header className="utility-heading"><div><p className="eyebrow">ICEBERG OPERATIONS GUIDE</p><h1>Iceberg snapshot expiration <em>for streaming tables</em></h1><p className="page-intro">A practical way to plan snapshot retention around frequent commits, rollback needs, and the separate lifecycle of stored object versions.</p></div></header>
    <div className="guide-content">
      <p>Apache Iceberg creates a new snapshot when a table write commits. Snapshot expiration removes eligible history from table metadata and can make older table states unavailable for time travel or rollback. Streaming workloads make the schedule more important because frequent successful commits can accumulate snapshots and metadata quickly.</p>
      <h2>What does Iceberg snapshot expiration do?</h2>
      <p>Expiration removes snapshots that are outside the configured retention rules. Iceberg can then delete data files that are no longer referenced by a snapshot kept for time travel or rollback. A file still needed by a retained snapshot remains reachable; the operation is not a blanket deletion of every object older than a date.</p>
      <h2>How should streaming tables change the retention plan?</h2>
      <p>Start with the business recovery window, then measure the write pattern. A streaming table that commits often can create many snapshots in a short period, while a long-running or retried write may still depend on files that look old to a separate cleanup job. A simple “keep the last N days” rule should therefore be checked against both the time-travel promise and the longest real write and retry path.</p>
      <ul>
        <li><strong>Protect recovery needs.</strong> Record how far back operators need to query, roll back, investigate incidents, or reproduce an audit result. Expiring snapshots can remove those historical states.</li>
        <li><strong>Measure the write lifecycle.</strong> Include normal commit duration, retries, backfills, and delayed jobs when deciding when unreferenced files are safe to classify as orphaned.</li>
        <li><strong>Separate snapshot history from metadata-file history.</strong> Iceberg’s <code>write.metadata.delete-after-commit.enabled</code> and <code>write.metadata.previous-versions-max</code> settings concern tracked metadata files. They do not replace snapshot expiration, and enabling deletion does not find metadata files that are already untracked.</li>
        <li><strong>Review changes before changing policy.</strong> Compare the proposed cutoff with retained snapshots, branches or tags in use, concurrent writes, and the object-store versioning policy.</li>
      </ul>
      <h2>How does orphan-file cleanup fit in?</h2>
      <p>Snapshot expiration and orphan-file cleanup solve different problems. Expiration removes eligible snapshots and their no-longer-needed files. The orphan-file procedure searches for files that are not referenced by table metadata, which can include leftovers from failed jobs or metadata files no longer tracked by the table.</p>
      <p>Use an orphan-file retention interval longer than the maximum expected write, retry, and backfill duration. Apache Iceberg documents a three-day default interval for orphan cleanup; that default is not automatically safe for every workload. A shorter interval can mistake an in-progress write for an orphan and risk table corruption. Confirm the engine, version, and effective options before adopting a runbook.</p>
      <h2>What should be reviewed before expiration runs?</h2>
      <ol>
        <li>Write down the supported time-travel and rollback window and identify snapshots or references that must remain available.</li>
        <li>Measure snapshot creation cadence, longest active commit, retries, and backfills from job history rather than assuming a fixed interval.</li>
        <li>Check the actual expiration options and engine behavior for the deployed Iceberg version.</li>
        <li>Review the planned orphan-file cutoff separately, with enough safety margin for active and delayed writes.</li>
        <li>Capture the table metadata and the object versions visible to the review role before any cleanup decision.</li>
        <li>After an approved maintenance operation, capture again and compare what changed. Keep missing permissions, concurrent writes, and incomplete inventory visible as limits.</li>
      </ol>
      <h2>Does expiring snapshots immediately remove every stored byte?</h2>
      <p>No. Expiration can remove current table references while an object-store versioning policy continues to retain older versions. Deleting a key in a versioned bucket may create a delete marker while previous versions remain stored and billable. Snapshot history, Iceberg file reachability, object-version retention, and physical storage removal are related observations, but they are not interchangeable facts.</p>
      <h2>What should a retention review record?</h2>
      <ul><li>Table and namespace, catalog, storage prefix, and capture time.</li><li>Snapshot IDs, timestamps, references, and the retention inputs that were actually observable.</li><li>Current and noncurrent object versions and delete markers visible to the scoped role.</li><li>Lifecycle rules, pending transitions, permission gaps, and metadata that could not be read.</li><li>Which conclusions are verified, retained, or inconclusive, with the exact coverage limits.</li></ul>
      <h2>How to verify an Iceberg deletion request</h2>
      <p>Define the table, partition, or time window first. Reconcile declared metadata references against observed object versions, then classify each target using the available evidence. A successful maintenance request, a delete marker, and proof that every stored version is gone are different facts. Keep those distinctions in the workpaper and record what the inspection role could not see.</p>
      <aside className="trust-boundary"><span><ShieldCheck size={17}/></span><div><strong>Preserve the evidence boundary.</strong><p>Bergscope supports read-only review and signed reports. It does not change snapshot retention, run object lifecycle policies, or certify a complete purge beyond the observed scope.</p></div></aside>
      <p>For orphan-file risks, see <Link href="/guides/iceberg-orphan-files">the Iceberg orphan-file review guide</Link> and <Link href="/guides/s3-delete-markers">the S3 delete-marker guide</Link>. To try the workflow with synthetic inputs, open the <Link href="/#sandbox">Bergscope sandbox</Link>.</p>
      <p className="guide-sources">Primary references: <a href="https://iceberg.apache.org/docs/latest/maintenance/" target="_blank" rel="noreferrer">Apache Iceberg maintenance documentation <ArrowUpRight size={13}/></a> · <a href="https://iceberg.apache.org/docs/latest/configuration/" target="_blank" rel="noreferrer">Iceberg table configuration <ArrowUpRight size={13}/></a></p>
    </div>
  </article>;
}
