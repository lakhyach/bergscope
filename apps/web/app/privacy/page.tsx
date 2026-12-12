import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy notice", description: "How Bergscope handles account, workspace, Iceberg metadata, and site analytics data.", alternates: { canonical: "/privacy" } };

export default function PrivacyPage() {
  return <article className="shell inner-page trust-content legal-content">
    <p className="eyebrow">LEGAL · LAST UPDATED 12 DECEMBER 2026</p>
    <h1>Privacy notice</h1>
    <p className="page-intro">This notice explains how Bergscope handles information when you visit bergscope.com, use the Iceberg storage and deletion evidence service, or contact us.</p>
    <p><strong>Operator and contact.</strong> Bergscope is operated by Lakhyajit Changmai in India as an independent software service. For privacy questions, access or deletion requests, contact <a href="mailto:hello@bergscope.com">hello@bergscope.com</a>. The same address reaches the Grievance Officer; see <a href="/grievance">Grievance redressal</a> for the process and response target. Please do not send passwords, cloud credentials, or table-row data by email.</p>

    <h2>Information we handle</h2>
    <ul>
      <li><strong>Account and workspace data:</strong> email address, password hash or GitHub account identifier, workspace name, roles, invitations, API-key labels and hashed API-key values, sign-in/session records, account activity, and the Terms/Privacy versions and timestamp recorded when you create an account.</li>
      <li><strong>Scan inputs and evidence:</strong> Iceberg metadata, manifests, object keys and version inventories, scan scope and configuration, findings, and generated reports. Object paths and metadata can reveal business-sensitive names. Do not upload table-row contents. The Inspector is designed to read metadata and list versions rather than read Parquet row data, but the permissions you grant and the contents of metadata determine what is observable.</li>
      <li><strong>Billing records:</strong> plan, subscription status, invoice references, and business/tax details needed for billing. Checkout and payment-card handling are provided by the payment provider shown during checkout; Bergscope does not receive full card numbers.</li>
      <li><strong>Support and operational data:</strong> messages you send us, service logs, security events, rate-limit events, and basic request/device information needed to operate and protect the service. If you submit the contact form, your message and contact details are sent to Resend for delivery to Bergscope’s support inbox.</li>
      <li><strong>Optional analytics:</strong> if you choose “Allow analytics,” Google Analytics receives page views and product-usage events, plus technical identifiers under its own terms. Events may include a public sandbox scenario and aggregate scan duration/count, export format, report-verification outcome, successful workspace creation, checkout plan/provider, and a successful contact submission with only its fixed topic choice. Contact names, email addresses, company names, and message text are not included in the contact event. We do not include report fingerprints, object paths, email addresses, workspace IDs, or scan inputs in these custom events. If you reject or have not chosen, the analytics tag and these events are not sent.</li>
    </ul>

    <h2>How we use information</h2>
    <p>We use information to provide scans, workspaces, signed reports, authentication, customer support, billing, service security, reliability, and product improvement. We do not sell personal information or use customer scan content to train general-purpose AI models.</p>

    <h2>Where data goes</h2>
    <p>The production web application runs on Hostinger infrastructure, with PostgreSQL provided by Neon and Redis by Upstash. Depending on the feature you use, information may also be processed by Google Analytics (only after opt-in), GitHub (if you choose GitHub sign-in), Resend (support email), and Dodo Payments (checkout and billing). Customer-controlled AWS or MinIO storage is accessed only for a scan you initiate and within its configured scope. These providers may process information in different countries under their own terms and privacy notices; the region depends on the provider configuration and feature used.</p>

    <h2>Retention and deletion</h2>
    <p>We retain account, workspace, scan, report, and billing records while needed to provide the service, protect its integrity, resolve disputes, and meet legal/accounting obligations. Session credentials expire and API keys are stored as digests so the original key cannot be retrieved. You may request account or data deletion at <a href="mailto:hello@bergscope.com">hello@bergscope.com</a>; we will verify the request and explain any records that must be retained. The product does not currently promise an automatic deletion deadline for every data category.</p>

    <h2>Security and international processing</h2>
    <p>We use access controls, hashed credentials, scoped workspace authorization, encrypted transport, and read-only cloud-access patterns. No internet service can promise absolute security. Providers may process information in countries other than yours; applicable safeguards and legal rights depend on your location and the provider involved.</p>

    <h2>Your choices and rights</h2>
    <p>You can reject optional analytics, change that choice through “Privacy settings” in the footer, and contact us to request access, correction, deletion, or other rights available under applicable law. India’s Digital Personal Data Protection Act, 2023 and its 2025 Rules have a phased commencement schedule. The Government notification schedules the main data-fiduciary provisions for 18 months after 13 November 2025 (13 May 2027), while specified provisions commence earlier. We will apply the provisions that are in force and update this notice as additional provisions take effect. You may also complain to the relevant data-protection authority where applicable.</p>

    <h2>Children and changes</h2>
    <p>Bergscope is a business service and is not directed to children. We may update this notice as the service or legal requirements change; the date above identifies the current version.</p>
  </article>;
}
