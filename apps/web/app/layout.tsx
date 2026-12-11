import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, BadgeCheck, Fingerprint, ShieldCheck } from "lucide-react";
import { SiteNavigation } from "@/components/site-navigation";
import { BergscopeMark } from "@/components/brand-mark";
import "./globals.css";

const origin = process.env.NEXT_PUBLIC_APP_URL ?? process.env.NEXT_PUBLIC_SITE_URL ?? "https://bergscope.com";
const measurementId = process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID;

function Brand() {
  return <Link className="brand" href="/" aria-label="Bergscope home">
    <span className="brand-mark"><BergscopeMark /></span>
    <span className="brand-wordmark">Berg<span className="brand-light">scope</span></span>
  </Link>;
}

export const metadata: Metadata = {
  metadataBase: new URL(origin),
  alternates: { canonical: "/" },
  icons: { icon: [{ url: "/favicon.ico", sizes: "any" }, { url: "/favicon-256.png", type: "image/png", sizes: "256x256" }, { url: "/favicon.svg", type: "image/svg+xml" }], apple: [{ url: "/apple-touch-icon.png", type: "image/png", sizes: "180x180" }] },
  title: { default: "Bergscope | Iceberg storage intelligence", template: "%s | Bergscope" },
  description: "Find Iceberg storage leaks and verify deletion with file-level lineage and signed, replayable evidence.",
  openGraph: { type: "website", url: origin, siteName: "Bergscope", title: "Bergscope", description: "See what remains in your Iceberg lakehouse. Prove what was deleted." },
  twitter: { card: "summary_large_image", title: "Bergscope", description: "See what remains in your Iceberg lakehouse. Prove what was deleted.", images: ["/og/polaris"] },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en">
    <head>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify({ "@context": "https://schema.org", "@type": "WebSite", name: "Bergscope", alternateName: ["Bergscope Iceberg Storage Intelligence"], url: origin }) }} />
      {measurementId ? <>
        <script async src={`https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(measurementId)}`} />
        <script dangerouslySetInnerHTML={{ __html: `window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config',${JSON.stringify(measurementId)},{anonymize_ip:true});` }} />
      </> : null}
      <link rel="preconnect" href="https://fonts.googleapis.com" />
      <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
    </head>
    <body>
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="site-header">
        <div className="shell nav-content">
          <Brand />
          <SiteNavigation />
          <div className="nav-actions">
            <Link className="nav-icon-link" href="/verify" aria-label="Verify an audit report" title="Verify a report"><BadgeCheck size={18}/></Link>
            <Link className="solid nav-action" href="/#sandbox">Run a free scan</Link>
          </div>
        </div>
      </header>
      <main id="main">{children}</main>
      <footer className="site-footer">
        <div className="shell footer-main">
          <div className="footer-brand-column">
            <Brand />
            <p>Storage accountability and deletion evidence for Apache Iceberg.</p>
            <span className="footer-assurance"><ShieldCheck size={14}/> Read-only observation · Replayable reports</span>
          </div>
          <nav aria-label="Product links"><strong>Product</strong><Link href="/#architecture">Reference architecture</Link><Link href="/#solutions">Solutions</Link><Link href="/#in-product">In the product</Link><Link href="/#sandbox">Interactive sandbox</Link></nav>
          <nav aria-label="Tools and evidence"><strong>Tools &amp; evidence</strong><Link href="/calculator">Storage cost calculator</Link><Link href="/reports/polaris">Sample audit report</Link><Link href="/verify">Report verifier</Link><Link href="/workspace">Workspace console</Link></nav>
          <nav aria-label="Trust and company"><strong>Trust</strong><Link href="/trust">Security boundary</Link><Link href="/verify"><Fingerprint size={14}/> Public verification</Link><Link href="/workspace">Connect a workspace <ArrowUpRight size={13}/></Link></nav>
        </div>
        <div className="shell footer-bottom"><span>© {new Date().getFullYear()} Bergscope</span><span>Apache Iceberg is an Apache Software Foundation project. Bergscope is independent.</span><Link href="/#sandbox">Run the sandbox <ArrowRight size={14}/></Link></div>
      </footer>
    </body>
  </html>;
}
