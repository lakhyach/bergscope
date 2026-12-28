import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { SiteNavigation } from "@/components/site-navigation";
import { HomeBrandLink } from "@/components/home-brand-link";
import { AnalyticsConsent } from "@/components/analytics-consent";
import { SandboxNavAction } from "@/components/sandbox-nav-action";
import { SiteSearch } from "@/components/site-search";
import { ServiceStatusNotice } from "@/components/service-status-notice";
import "./globals.css";

const origin = process.env.NEXT_PUBLIC_APP_URL ?? process.env.NEXT_PUBLIC_SITE_URL ?? "https://bergscope.com";
const measurementId = process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID;

export const metadata: Metadata = {
  metadataBase: new URL(origin),
  icons: { icon: [{ url: "/favicon.svg?v=2", type: "image/svg+xml", sizes: "any" }], apple: [{ url: "/apple-touch-icon.png", type: "image/png", sizes: "180x180" }] },
  title: { default: "Bergscope | Apache Iceberg Storage Evidence", template: "%s | Bergscope" },
  description: "Bergscope helps Apache Iceberg teams investigate orphaned files and retained S3 object versions with scoped, read-only analysis and signed, replayable evidence.",
  openGraph: { type: "website", siteName: "Bergscope", title: "Bergscope", description: "Read-only evidence for Iceberg storage.", images: [{ url: "/og/home-v4", width: 1200, height: 630, alt: "Bergscope — Read-only evidence for Iceberg storage" }] },
  twitter: { card: "summary_large_image", title: "Bergscope", description: "Read-only evidence for Iceberg storage.", images: ["/og/home-v4"] },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" data-scroll-behavior="smooth">
    <head>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify([
        { "@context": "https://schema.org", "@type": "WebSite", "@id": `${origin}/#website`, name: "Bergscope", alternateName: ["Bergscope Iceberg Storage Evidence", "Bergscope Apache Iceberg Storage Accountability"], url: origin, publisher: { "@id": `${origin}/#organization` } },
        { "@context": "https://schema.org", "@type": "Organization", "@id": `${origin}/#organization`, name: "Bergscope", url: origin, sameAs: ["https://github.com/lakhyach/bergscope", "https://www.linkedin.com/company/bergscope/", "https://www.saashub.com/bergscope"], logo: new URL("/favicon-256.png", origin).href, contactPoint: { "@type": "ContactPoint", email: "hello@bergscope.com", contactType: "customer support" } },
        { "@context": "https://schema.org", "@type": "SoftwareApplication", name: "Bergscope", applicationCategory: "BusinessApplication", operatingSystem: "Web", url: origin, publisher: { "@id": `${origin}/#organization` }, description: "Bergscope helps Apache Iceberg teams reconcile table metadata with observed object versions and produce scoped, read-only storage and deletion evidence." },
      ]) }} />
      <link rel="preconnect" href="https://fonts.googleapis.com" />
      <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
    </head>
    <body>
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="site-header">
        <div className="shell nav-content">
          <HomeBrandLink />
          <SiteNavigation />
          <div className="nav-actions">
            <a className="nav-icon-link" href="https://github.com/lakhyach/bergscope/tree/main/cli" target="_blank" rel="noreferrer" aria-label="Bergscope open-source CLI on GitHub" title="Open-source CLI"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 .9a11.1 11.1 0 0 0-3.51 21.63c.56.1.76-.24.76-.54v-2.08c-3.1.67-3.76-1.32-3.76-1.32-.51-1.3-1.24-1.65-1.24-1.65-1.01-.69.08-.68.08-.68 1.12.08 1.71 1.15 1.71 1.15 1 .1.78 2.17 3.53 1.67.1-.72.39-1.21.7-1.49-2.48-.28-5.09-1.24-5.09-5.52 0-1.22.44-2.22 1.15-3-.12-.28-.5-1.43.11-2.98 0 0 .94-.3 3.05 1.15a10.6 10.6 0 0 1 5.55 0c2.12-1.45 3.05-1.15 3.05-1.15.61 1.55.23 2.7.12 2.98.71.78 1.14 1.78 1.14 3 0 4.29-2.62 5.23-5.11 5.51.4.35.75 1.02.75 2.06v3.05c0 .3.2.65.77.54A11.1 11.1 0 0 0 12 .9Z"/></svg></a>
            <a className="nav-icon-link" href={process.env.NEXT_PUBLIC_LINKEDIN_URL ?? "https://www.linkedin.com/company/bergscope/"} target="_blank" rel="noreferrer" aria-label="Bergscope on LinkedIn" title="LinkedIn"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5.2 3.3a2.1 2.1 0 1 1 0 4.2 2.1 2.1 0 0 1 0-4.2ZM3.4 9h3.7v11.7H3.4V9Zm5.9 0h3.5v1.6h.1a3.8 3.8 0 0 1 3.4-1.9c3.7 0 4.4 2.4 4.4 5.5v6.5H17v-5.8c0-1.4 0-3.2-2-3.2s-2.3 1.5-2.3 3.1v5.9H9.3V9Z"/></svg></a>
            <SiteSearch />
            <SandboxNavAction />
          </div>
        </div>
      </header>
      <ServiceStatusNotice />
      <main id="main">{children}</main>
      <footer className="site-footer">
        <div className="shell footer-main">
          <div className="footer-brand-column">
            <HomeBrandLink />
            <p>Storage accountability and deletion evidence for Apache Iceberg.</p>
            <span className="footer-assurance"><ShieldCheck size={14}/> Read-only observation · Replayable reports</span>
            <a className="footer-badge" href="https://www.saashub.com/bergscope?utm_source=badge&utm_campaign=badge&utm_content=bergscope&badge_variant=color&badge_kind=approved" target="_blank" rel="noreferrer">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/saashub-approved.png" alt="Approved on SaaSHub" width="150" />
            </a>
          </div>
          <nav aria-label="Product"><strong>Product</strong><Link href="/product">Platform overview</Link><a href="https://github.com/lakhyach/bergscope/tree/main/cli" target="_blank" rel="noreferrer">Open-source CLI</a></nav>
          <nav aria-label="Resources"><strong>Resources</strong><Link href="/docs">Documentation</Link><Link href="/blog">Field notes</Link><Link href="/events">Events and office hours</Link><Link href="/calculator">Storage cost calculator</Link><Link href="/reports/polaris">Sample audit report</Link><Link href="/verify">Report verifier</Link></nav>
          <nav aria-label="Company"><strong>Company</strong><Link href="/about">About Bergscope</Link><Link href="/trust">Security boundary</Link><Link href="/trust#verification">Public verification</Link><Link href="/workspace">Connect a workspace</Link><Link href="/privacy">Privacy</Link><Link href="/cookies">Cookies &amp; analytics</Link><Link href="/terms">Terms</Link><Link href="/refund-policy">Refunds &amp; cancellation</Link><Link href="/grievance">Grievance redressal</Link><Link href="/contact">Contact</Link></nav>
        </div>
        <div className="shell footer-bottom">
          <span>© {new Date().getFullYear()} Bergscope</span>
          <span className="footer-disclaimer">Apache Iceberg is an Apache Software Foundation project. Bergscope is independent and is not affiliated with the Apache Software Foundation.</span>
          <div className="footer-utilities"><button className="footer-privacy-button" type="button" data-open-analytics-preferences>Privacy settings</button><Link href="/contact">Contact us <ArrowRight size={14}/></Link></div>
        </div>
      </footer>
      <AnalyticsConsent measurementId={measurementId} />
    </body>
  </html>;
}
