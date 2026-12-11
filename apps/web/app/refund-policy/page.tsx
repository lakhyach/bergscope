import type { Metadata } from "next";

export const metadata: Metadata = { title: "Refund and cancellation policy", description: "How to manage or cancel a Bergscope subscription and request billing help.", alternates: { canonical: "/refund-policy" } };

export default function RefundPolicyPage() {
  return <article className="shell inner-page trust-content legal-content">
    <p className="eyebrow">BILLING · LAST UPDATED 11 DECEMBER 2026</p>
    <h1>Refunds and cancellation</h1>
    <p className="page-intro">The checkout page identifies the merchant, plan, billing period, price, and applicable taxes before you pay. Review those details before confirming a subscription.</p>
    <h2>Canceling renewal</h2>
    <p>For Dodo Payments or another merchant-of-record purchase, use the subscription-management link in your receipt or contact the merchant through the receipt. For Stripe purchases, the workspace billing page can open the Stripe customer portal. If you cannot access the management link, contact <a href="mailto:hello@bergscope.com">hello@bergscope.com</a> and include the account email and invoice reference, never payment-card details.</p>
    <p>Unless the checkout or applicable law says otherwise, cancellation prevents the next renewal and does not automatically refund a period already paid. Access may continue through the paid period. We do not charge a cancellation fee.</p>
    <h2>Refund requests</h2>
    <p>For duplicate charges, mistaken purchases, service-access problems, or other billing concerns, contact the merchant shown on your receipt first, or write to <a href="mailto:hello@bergscope.com">hello@bergscope.com</a> with the invoice reference and a short description. We review requests promptly and coordinate with the payment merchant where necessary. Refund eligibility and timing depend on the merchant's terms, payment-network rules, and applicable law.</p>
    <p>Nothing in this policy limits a refund, withdrawal, chargeback, or other right that cannot be waived under applicable law. Approved refunds are returned through the original payment method when supported by the merchant.</p>
    <h2>Free tools and trials</h2>
    <p>The public synthetic sandbox, calculator, and report verifier are available without a paid subscription. If a trial or introductory offer is presented, its duration, eligibility, and conversion terms are displayed before enrollment.</p>
  </article>;
}
