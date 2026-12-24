import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Check } from "lucide-react";
import { planPrices, planPriceLabel } from "@/lib/plan-prices";

export const metadata: Metadata = {
  title: "Plans and pricing",
  description: "Compare Bergscope plans for read-only Iceberg storage reviews, scheduled monitors, and replayable evidence.",
  alternates: { canonical: "/pricing" },
};

const plans = [
  {
    id: "design_partner",
    name: "Design Partner",
    price: planPriceLabel(planPrices.design_partner.monthlyUsd),
    summary: "For teams validating a first Iceberg storage review with Bergscope.",
    limits: ["10 evidence runs per month", "25 Iceberg tables per capture", "2 scheduled monitors", "One agreed S3 bucket prefix"],
    detail: "Includes scoped onboarding review and feedback sessions during the design-partner pilot. The first accepted scan or monitor binds the workspace to the agreed bucket prefix; a second prefix is blocked.",
    action: "Join the design-partner pilot",
  },
  {
    id: "platform",
    name: "Platform",
    price: planPriceLabel(planPrices.platform.monthlyUsd),
    summary: "For platform and FinOps teams running recurring, scoped reviews.",
    limits: ["30 evidence runs per month", "100 Iceberg tables per capture", "10 scheduled monitors", "Multiple configured prefixes"],
    detail: "Includes read-only storage reconciliation, report exports, workspace API access, and replayable deletion workpapers within the published usage limits.",
    action: "Choose Platform",
    featured: true,
  },
  {
    id: "enterprise",
    name: "Enterprise",
    price: planPriceLabel(planPrices.enterprise.monthlyUsd),
    summary: "For organizations coordinating larger evidence programs.",
    limits: ["150 evidence runs per month", "500 Iceberg tables per capture", "50 scheduled monitors", "Multiple configured prefixes"],
    detail: "Includes scoped catalog onboarding review and enterprise support. Contact Bergscope to agree implementation scope and support expectations before subscribing.",
    action: "Explore Enterprise",
  },
];

export default function PricingPage() {
  return <div className="pricing-page">
    <section className="pricing-hero shell">
      <p className="eyebrow pricing-eyebrow">BERGSCOPE PLANS</p>
      <h1>Evidence reviews that fit your lakehouse.</h1>
      <p>Start with a bounded Iceberg review, then choose the monthly run, capture, and monitor allowance your team needs. All plans use read-only inspection and signed, replayable workpapers.</p>
      <small>Prices are shown in USD per month. The hosted checkout displays the billing currency, taxes, renewal terms, and final amount before payment.</small>
    </section>
    <section className="pricing-section pricing-page-plans" aria-label="Subscription plans">
      <div className="shell">
        <div className="pricing-grid">{plans.map(plan => <article key={plan.id} className={`pricing-plan pricing-plan-${plan.id}${plan.featured ? " pricing-featured" : ""}`}>
          {plan.featured && <span className="pricing-recommended">MOST POPULAR</span>}
          <h2>{plan.name}</h2><p className="pricing-summary">{plan.summary}</p>
          <p className="price">{plan.price} <small>/ month</small></p>
          <ul>{plan.limits.map(limit => <li key={limit}><Check size={16} aria-hidden="true"/>{limit}</li>)}</ul>
          <p>{plan.detail}</p>
          <Link className={`button ${plan.featured ? "solid" : "outline-button"}`} href={`/workspace/signup?plan=${plan.id}`}>{plan.action}<ArrowRight size={16}/></Link>
        </article>)}</div>
        <p className="pricing-footnote">Customer scans are counted when accepted into the queue; Bergscope’s exact official synthetic sample bundles are excluded. Capture limits count distinct non-baseline Iceberg tables. Scheduled monitors are limited by plan; monitor intervals can be configured from 1 to 168 hours. Design Partner scope is limited to one agreed S3 bucket prefix. Scan results depend on source coverage, permissions, and capture time.</p>
      </div>
    </section>
    <section className="pricing-next shell">
      <div><p className="eyebrow">NOT SURE WHERE TO START?</p><h2>Review a sample before connecting your own scope.</h2><p>Try the synthetic sandbox or read the security boundary before creating a workspace.</p></div>
      <div className="pricing-next-actions"><Link className="button solid" href="/#sandbox">Try the sandbox <ArrowRight size={16}/></Link><Link className="pricing-next-link" href="/trust">Read security notes <ArrowRight size={16}/></Link><Link className="pricing-next-link" href="/contact">Talk to Bergscope <ArrowRight size={16}/></Link></div>
    </section>
  </div>;
}
