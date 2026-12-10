import type { Metadata } from "next";
export const metadata: Metadata = { title: "Security and evidence boundaries" };
export default function Page() {
  return <section className="shell inner-page trust-content">
    <p className="eyebrow">SECURITY &amp; EVIDENCE</p><h1>Trust the evidence.</h1>
    <p className="page-intro">Observe metadata and object versions with a scoped role, or upload a bundle produced locally.</p>
    <h2>Read-only acquisition</h2><p>The Inspector reads Iceberg metadata JSON and Avro files and lists object versions within a declared bucket prefix. It does not request row-file reads or write and delete permissions. AWS roles use a workspace-specific ExternalId. MinIO access is assigned to one workspace and prefix by the operator.</p>
    <h2>Offline data handling</h2><p>A bundle can contain object paths, table names, partition values and Iceberg statistics. Review sensitivity before sharing it. Uploads are workspace-scoped and separate from the public sandbox.</p>
    <h2>Coverage and signing</h2><p>The verifier distinguishes retained objects, observed absence, and inconclusive evidence. Observed absence is limited to declared scope and baseline. The JSON report contains a SHA-256 fingerprint and Ed25519 signature. Public receipts expose the fingerprint and timestamps only.</p>
    <h2>Independent review</h2><p>Use the <a href="/verify">public verifier</a> to validate a signature or find a published receipt, and replay the report with the bundle and engine. The issuer timestamp and Bergscope’s observation receipt record different events.</p>
  </section>;
}
