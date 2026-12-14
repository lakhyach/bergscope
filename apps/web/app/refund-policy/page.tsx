import type { Metadata } from "next";

export const metadata: Metadata = { title: "Refund and cancellation policy", description: "How to manage or cancel a Bergscope subscription and request billing help.", alternates: { canonical: "/refund-policy" } };

export default function RefundPolicyPage() {
  return <article className="shell inner-page trust-content legal-content">
    <p className="eyebrow">BILLING · LAST UPDATED 14 DECEMBER 2026</p>
    <h1>Refunds and cancellation</h1>
    <p className="page-intro">The checkout page identifies the merchant, plan, billing period, price, and applicable taxes before you pay. Review those details before confirming a subscription.</p>
    <p><strong>Operator and billing contact.</strong> Bergscope is operated by Lakhyajit Changmai at Chiring Chapori, Dibrugarh, Assam 786001, India. For billing questions, contact <a href="mailto:hello@bergscope.com">hello@bergscope.com</a> or <a href="tel:+918638810072">+91 86388 10072</a>.</p>
    <p>Bergscope subscriptions provide online access to software and digital reports. No physical product is shipped, and no shipping or restocking charge applies.</p>
    <h2>Canceling renewal</h2>
    <p>For a Dodo Payments subscription, use the subscription-management link in your receipt. If you cannot find or access it, contact <a href="mailto:hello@bergscope.com">hello@bergscope.com</a> and include the account email and invoice reference, never payment-card details. Bergscope’s workspace does not currently provide a self-service billing portal.</p>
    <p>Cancellation prevents future renewals and does not, by itself, refund a period already paid. Access may continue through the paid period if the merchant keeps the subscription active. Bergscope does not add a cancellation fee. This does not limit a consumer’s right to cancel or seek a refund where the checkout terms or applicable law provides one.</p>
    <h2>Refund requests</h2>
    <p>For a duplicate or unrecognized charge, a checkout error, or a service that was not provided as described, contact Dodo Payments through the support route on your receipt and contact Bergscope at <a href="mailto:hello@bergscope.com">hello@bergscope.com</a>. Include the account email, invoice or payment reference, the date, and a short description; never send a card number, password, API key, or cloud credential. We will review the service issue and coordinate with Dodo Payments where needed. Dodo Payments is the merchant of record for configured subscriptions, so it may handle payment collection and the actual refund. Approved refunds are returned to the original payment method when supported. The merchant’s buyer terms, payment-network rules, and applicable law determine the available refund route and timing.</p>
    <p>Nothing in this policy makes a statutory refund right conditional on a discretionary exception or limits a right that cannot be waived. If Bergscope accepts a refund request that it is responsible for processing, we will arrange it within the reasonable period required by applicable law.</p>
    <p>You may also dispute a payment through your payment provider or card issuer where their rules and applicable law allow it. This policy does not remove that option or any statutory withdrawal, refund, or chargeback right.</p>
    <h2>Free tools and trials</h2>
    <p>The public synthetic sandbox, calculator, and report verifier are available without a paid subscription. If a trial or introductory offer is presented, its duration, eligibility, and conversion terms are displayed before enrollment.</p>
  </article>;
}

