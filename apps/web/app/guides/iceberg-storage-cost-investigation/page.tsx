import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Investigate Apache Iceberg storage costs on S3",
  description: "A practical investigation of Iceberg storage growth, noncurrent S3 versions, retention and cost estimates, with a reproducible review checklist.",
  alternates: { canonical: "/guides/iceberg-storage-cost-investigation" },
};

export default function Page() {
  return <article className="shell inner-page guide-page">
    <header className="utility-heading"><div><p className="eyebrow">ICEBERG OPERATIONS GUIDE</p>
      <h1>Investigate Apache Iceberg storage costs on S3</h1>
      <p className="page-intro">Separate table growth, retained snapshots and noncurrent object versions before estimating recoverable spend.</p>
    </div></header>
    <div className="guide-content">
      <p>Start with the bill and a defined storage prefix. Iceberg metadata can explain references to files, while S3 inventory describes the object versions visible to your credentials. Neither source alone establishes that a file is safe to remove.</p>
      <h2>1. Establish the billing baseline</h2>
      <p>Record the bucket, region, storage classes, billing period and actual storage charges. Separate request, retrieval, replication and transfer costs. A single point-in-time listing cannot reconstruct the whole month’s bill.</p>
      <h2>2. Trace the table references</h2>
      <p>Collect the current metadata location and retained snapshots for every table sharing the prefix. Follow manifest lists and manifests to data and delete files. Record unreadable metadata and concurrent writes as coverage limitations.</p>
      <h2>3. Inspect object versions</h2>
      <p>Compare exact object keys with the version inventory. A delete marker can hide a current object while older versions remain stored. Check retention, Object Lock and lifecycle rules before interpreting any noncurrent version as a recovery candidate.</p>
      <h2>4. Estimate and review</h2>
      <p>For each storage class, multiply eligible GiB by its applicable monthly rate. For example, 200 eligible GiB at $0.023 per GiB-month is $4.60 per month before minimum retention, retrieval, request and other charges. This is a scenario estimate; actual savings depend on when eligible bytes are removed.</p>
      <h2>5. Preserve the evidence</h2>
      <p>Record the capture time, table identities, prefix, permissions, exclusions and rate assumptions. Have the table owner review candidates against active writes and retention obligations. Repeat the capture with the same scope to compare observations over time.</p>
      <p>Use the <Link href="/calculator">storage cost calculator</Link> to model a scenario, or explore the <Link href="/docs">Bergscope evidence workflow</Link> for signed, read-only reports. Bergscope does not delete objects.</p>
      <p className="guide-sources">References · <a href="https://iceberg.apache.org/docs/latest/maintenance/">Apache Iceberg maintenance</a> · <a href="https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html">Amazon S3 versioning</a></p>
      <Link className="button outline-button" href="/guides/s3-delete-markers">Read about S3 delete markers</Link>
    </div>
  </article>;
}
