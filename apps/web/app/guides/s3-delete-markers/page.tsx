import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "S3 delete markers and Iceberg storage costs",
  description: "Learn why a deleted S3 key can retain billable versions and how to review Iceberg references, version inventory, and lifecycle evidence.",
  alternates: { canonical: "/guides/s3-delete-markers" },
};

export default function Page() {
  return <article className="shell inner-page guide-page">
    <header className="utility-heading"><div><p className="eyebrow">ICEBERG OPERATIONS GUIDE</p>
      <h1>S3 delete markers and Iceberg storage costs</h1>
      <p className="page-intro">A deleted key can still have stored versions. Here is how to investigate the difference before making a storage or deletion claim.</p></div></header>
    <div className="guide-content">
      <p>In a versioning-enabled S3 bucket, a simple delete adds a delete marker. Previous versions can remain stored and billable. Iceberg references and S3 version inventory answer different questions, so review both within an explicit scope.</p>
      <h2>Why does a missing key still cost money?</h2>
      <p>A normal GET can return 404 when the current version is a delete marker. Listing versions can still reveal noncurrent data versions. Storage class, minimum storage duration and contracted rates affect the actual bill.</p>
      <h2>What should the review capture?</h2>
      <ol><li>Record the bucket, literal prefix, capture time and permissions used for the listing.</li>
        <li>Enumerate current and noncurrent versions and delete markers, recording any pagination or access gaps.</li>
        <li>Trace the relevant Iceberg metadata, snapshots and manifests to exact object paths. Include other known table owners of the prefix.</li>
        <li>Inspect lifecycle rules for noncurrent expiration and transitions. A configured rule alone does not prove that processing has completed.</li>
        <li>Estimate candidate charges using measured bytes and applicable rates. Review retention and active writers with the table owner before any cleanup.</li></ol>
      <h2>Can this prove permanent deletion?</h2>
      <p>Only within the observed scope and time window. A missing key or a delete marker alone cannot establish that all historical versions or replicas were removed. Preserve the source inventory, permission boundary and any inconclusive targets with the review.</p>
      <h2>Try the workflow</h2>
      <p>Use the <Link href="/calculator">storage cost calculator</Link> for a local estimate, or explore the <Link href="/#sandbox">synthetic sandbox</Link> to see how evidence is presented. For a real review, <Link href="/contact">contact Bergscope</Link> to agree on the scope.</p>
      <p className="guide-sources">Primary references · <a href="https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html">AWS object version deletion</a> · <a href="https://iceberg.apache.org/docs/latest/maintenance/">Iceberg maintenance</a></p>
    </div>
  </article>;
}
