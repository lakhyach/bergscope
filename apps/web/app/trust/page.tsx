import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, Database, Eye, Fingerprint, KeyRound, ShieldCheck } from "lucide-react";

export const metadata: Metadata = { title: "Security and evidence boundaries", description: "Review Bergscope’s read-only acquisition model, access boundaries, report signing, and limits on what an Iceberg storage inspection can establish.", alternates: { canonical: "/trust" } };

const controls = [
  { icon: Database, title: "Read-only acquisition", body: "The Inspector reads Iceberg metadata and lists object versions within a declared bucket prefix. It does not request row-file reads or write and delete permissions." },
  { icon: KeyRound, title: "Scoped access", body: "AWS roles use a workspace-specific ExternalId. MinIO access can be limited by the operator to one workspace and object prefix." },
  { icon: Eye, title: "Explicit coverage limits", body: "Reports distinguish retained objects, observed absence, and inconclusive evidence. An absence claim only covers the declared scope and baseline." },
  { icon: Fingerprint, title: "Replayable signing", body: "JSON workpapers include a SHA-256 fingerprint and Ed25519 signature. Public receipts expose fingerprints and timestamps only." },
];

export default function Page() {
  return <section className="shell inner-page utility-page trust-content">
    <header className="utility-heading trust-heading">
      <div><p className="eyebrow"><ShieldCheck size={14}/> SECURITY &amp; EVIDENCE</p><h1>Trust the evidence.<br/> <em>Know its boundary.</em></h1>
        <p className="page-intro">Observe metadata and object versions with a scoped role, or upload a bundle produced locally. Bergscope records what it could inspect and where observation stops.</p>
      </div>
      <aside className="utility-stamp trust-stamp"><span><ShieldCheck size={16}/> OBSERVATION MODEL</span><strong>Metadata only</strong><small>No table row data is copied into an evidence run.</small></aside>
    </header>
    <div className="trust-grid">
      {controls.map(({icon: Icon, title, body}) => <article className="trust-card" key={title}>
        <span className="trust-card-icon"><Icon size={19}/></span><h2>{title}</h2><p>{body}</p>
      </article>)}
    </div>
    <aside className="trust-boundary"><span><ShieldCheck size={17}/></span><div><strong>Evidence is bounded to observed scope.</strong><p>A verifier can establish whether a report was signed and whether its fingerprint matches a published receipt. Issuer time and Bergscope’s observation receipt describe separate events.</p></div><Link href="/verify">Open public verifier <ArrowUpRight size={15}/></Link></aside>
  </section>;
}
