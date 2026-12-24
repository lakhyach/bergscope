import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, Database, Fingerprint, ShieldCheck } from "lucide-react";

export const metadata: Metadata = {
  title: "About Bergscope | Iceberg storage evidence",
  description: "Bergscope helps Apache Iceberg teams trace metadata references to stored object versions and review bounded, replayable storage and deletion evidence.",
  alternates: { canonical: "/about" },
  openGraph: {
    type: "website",
    url: "/about",
    title: "About Bergscope",
    description: "Read-only storage accountability and deletion evidence for Apache Iceberg.",
  },
};

const principles = [
  { icon: Database, title: "Follow the metadata", body: "Trace Iceberg metadata references through manifests and data files, then compare the declared graph with observed object versions." },
  { icon: ShieldCheck, title: "Keep the scope explicit", body: "Bergscope is designed around read-only inspection and reports that describe what was observed, what was not, and where evidence stops." },
  { icon: Fingerprint, title: "Make results reviewable", body: "Export signed workpapers that teams can retain, replay, and check independently with the public report verifier." },
];

export default function AboutPage() {
  const origin = process.env.NEXT_PUBLIC_APP_URL ?? process.env.NEXT_PUBLIC_SITE_URL ?? "https://bergscope.com";
  const schema = {
    "@context": "https://schema.org",
    "@type": "AboutPage",
    name: "About Bergscope",
    url: new URL("/about", origin).href,
    mainEntity: { "@type": "Organization", name: "Bergscope", url: origin, email: "hello@bergscope.com", logo: new URL("/favicon-256.png", origin).href },
  };

  return <>
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(schema) }} />
    <section className="shell inner-page utility-page trust-content">
      <header className="utility-heading trust-heading">
        <div>
          <p className="eyebrow"><Database size={14}/> ABOUT BERGSCOPE</p>
          <h1>Storage accountability<br/> <em>for Apache Iceberg.</em></h1>
          <p className="page-intro">Bergscope is a read-only inspection and evidence product for teams that need to understand how Iceberg metadata relates to stored object versions, retention, and deletion outcomes.</p>
        </div>
        <aside className="utility-stamp trust-stamp"><span><ShieldCheck size={16}/> PRODUCT SCOPE</span><strong>Metadata to evidence</strong><small>Trace references, inspect object versions, and preserve a reviewable record.</small></aside>
      </header>
      <div className="trust-grid">
        {principles.map(({ icon: Icon, title, body }) => <article className="trust-card" key={title}>
          <span className="trust-card-icon"><Icon size={19}/></span><h2>{title}</h2><p>{body}</p>
        </article>)}
      </div>
      <aside className="trust-boundary"><span><ShieldCheck size={17}/></span><div><strong>Evidence has a declared boundary.</strong><p>Reports describe a specific observed scope; they do not claim to prove conditions beyond the data and permissions available to that run.</p></div><Link href="/product">Explore the product <ArrowUpRight size={15}/></Link></aside>
      <nav className="about-links" aria-label="Explore Bergscope">
        <Link href="/calculator">Estimate storage recovery <ArrowUpRight size={14}/></Link>
        <Link href="/reports/polaris">View a sample report <ArrowUpRight size={14}/></Link>
        <Link href="/trust">Review security boundaries <ArrowUpRight size={14}/></Link>
        <Link href="/guides/iceberg-orphan-files">Read the Iceberg orphan files guide <ArrowUpRight size={14}/></Link>
      </nav>
    </section>
  </>;
}
