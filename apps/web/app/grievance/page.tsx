import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Grievance redressal",
  description: "How to contact Bergscope about a service, privacy, billing, or consumer grievance.",
  alternates: { canonical: "/grievance" },
};

export default function GrievancePage() {
  return <article className="shell inner-page trust-content legal-content">
    <p className="eyebrow">SUPPORT · LAST UPDATED 14 DECEMBER 2026</p>
    <h1>Grievance redressal</h1>
    <p className="page-intro">Contact Bergscope about a service issue, privacy request, billing concern, or consumer grievance. This channel is monitored by the independent operator.</p>
    <p>Bergscope is delivered online and does not ship physical goods. Support and grievance requests are handled remotely by email at the contact below.</p>

    <h2>Grievance officer</h2>
    <p><strong>Lakhyajit Changmai · Grievance Officer</strong><br />Address: Chiring Chapori, Dibrugarh, Assam 786001, India<br />Email: <a href="mailto:hello@bergscope.com">hello@bergscope.com</a><br />Phone: <a href="tel:+918638810072">+91 86388 10072</a><br />Website: <a href="https://bergscope.com">bergscope.com</a></p>
    <p>Include the email associated with your account, a short description, and any relevant report or invoice reference. Do not include passwords, API keys, payment-card details, cloud credentials, or table-row data. We will acknowledge a consumer grievance within 48 hours, provide you with a copy of the complaint as recorded, and redress it within one month of receipt. If we need more information, we will contact you promptly; a request for information does not replace the grievance response. You may also use the Government of India’s <a href="https://consumerhelpline.gov.in/" target="_blank" rel="noreferrer">National Consumer Helpline</a> where applicable.</p>

    <h2>Upcoming rule changes</h2>
    <p>The Consumer Protection (E-Commerce) (Amendment) Rules, 2026 are scheduled to take effect on 1 January 2027. They change certain disclosure and consumer-helpline obligations for covered e-commerce entities. Bergscope does not claim a National Consumer Helpline partnership unless one has been established; this notice will be updated as the applicable requirements take effect.</p>

    <h2>What happens next</h2>
    <ol>
      <li>We acknowledge receipt and may ask for information needed to identify the account or issue.</li>
      <li>We review the report, billing, privacy, or service concern and explain the outcome or next steps by email.</li>
      <li>Where a payment merchant handles the transaction, we may direct you to the merchant shown on your receipt for payment-specific refunds or subscription management.</li>
    </ol>

    <p>For account deletion or privacy requests, see the <a href="/privacy">Privacy notice</a>. For subscriptions and refunds, see <a href="/refund-policy">Refunds and cancellation</a>. Nothing here limits rights available under applicable law.</p>
  </article>;
}

