import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, BadgeCheck, Fingerprint, ShieldCheck } from "lucide-react";
import { SiteNavigation } from "@/components/site-navigation";
import { BergscopeMark } from "@/components/brand-mark";
import { AnalyticsConsent } from "@/components/analytics-consent";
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
  openGraph: { type: "website", url: origin, siteName: "Bergscope", title: "Bergscope", description: "Read-only evidence for Iceberg storage.", images: [{ url: "/og/home-v3", width: 1200, height: 630, alt: "Bergscope — Read-only evidence for Iceberg storage" }] },
  twitter: { card: "summary_large_image", title: "Bergscope", description: "Read-only evidence for Iceberg storage.", images: ["/og/home-v3"] },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en">
    <head>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify([
        { "@context": "https://schema.org", "@type": "WebSite", name: "Bergscope", alternateName: ["Bergscope Iceberg Storage Intelligence"], url: origin },
        { "@context": "https://schema.org", "@type": "Organization", name: "Bergscope", url: origin, logo: new URL("/favicon-256.png", origin).href, contactPoint: { "@type": "ContactPoint", email: "hello@bergscope.com", contactType: "customer support" } },
        { "@context": "https://schema.org", "@type": "SoftwareApplication", name: "Bergscope", applicationCategory: "BusinessApplication", operatingSystem: "Web", url: origin, description: "Iceberg storage leak detection and bounded deletion evidence with object-version reconciliation." },
      ]) }} />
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
          <nav aria-label="Tools and evidence"><strong>Tools &amp; evidence</strong><Link href="/calculator">Storage cost calculator</Link><Link href="/reports/polaris">Sample audit report</Link><Link href="/verify">Report verifier</Link><Link href="/workspace">Workspace console</Link><Link href="/guides/iceberg-orphan-files">Iceberg orphan files</Link><Link href="/guides/iceberg-snapshot-retention">Snapshot retention</Link></nav>
          <nav aria-label="Trust and company"><strong>Trust &amp; company</strong><Link href="/about">About Bergscope</Link><Link href="/trust">Security boundary</Link><Link href="/verify"><Fingerprint size={14}/> Public verification</Link><Link href="/workspace">Connect a workspace <ArrowUpRight size={13}/></Link><Link href="/grievance">Grievance redressal</Link><Link href="/privacy">Privacy</Link><Link href="/cookies">Cookies &amp; analytics</Link><Link href="/terms">Terms</Link><Link href="/refund-policy">Refunds &amp; cancellation</Link><Link href="mailto:hello@bergscope.com">Contact</Link></nav>
        </div>
        <div className="shell footer-bottom"><span>© {new Date().getFullYear()} Bergscope</span><span>Apache Iceberg is an Apache Software Foundation project. Bergscope is independent.</span><button className="footer-privacy-button" type="button" data-open-analytics-preferences>Privacy settings</button><Link href="/#sandbox">Run the sandbox <ArrowRight size={14}/></Link></div>
      </footer>
      {measurementId ? <AnalyticsConsent measurementId={measurementId} /> : null}
    </body>
  </html>;
}
