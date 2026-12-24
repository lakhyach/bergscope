import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy notice", description: "How Bergscope handles account, workspace, Iceberg metadata, and site analytics data.", alternates: { canonical: "/privacy" } };

export default function PrivacyPage() {
  return <article className="shell inner-page trust-content legal-content">
    <p className="eyebrow">LEGAL · LAST UPDATED 15 DECEMBER 2026</p>
    <h1>Privacy notice</h1>
    <p className="page-intro">This notice explains how Bergscope handles information when you visit bergscope.com, use the Iceberg storage and deletion evidence service, or contact us.</p>
    <p><strong>Operator and contact.</strong> Bergscope is an independently operated online software service. For privacy questions, access or deletion requests, contact <a href="mailto:hello@bergscope.com">hello@bergscope.com</a>. See <a href="/grievance">Grievance redressal</a> for the process and response target. Please do not send passwords, cloud credentials, or table-row data by email.</p>

    <h2>Information we handle</h2>
    <ul>
      <li><strong>Account and workspace data:</strong> email address, password hash or GitHub account identifier, workspace name, roles, invitations, API-key labels and hashed API-key values, sign-in/session records, account activity, and the Terms/Privacy versions and timestamp recorded when you create an account.</li>
      <li><strong>Scan inputs and evidence:</strong> Iceberg metadata, manifests, object keys and version inventories, scan scope and configuration, findings, and generated reports. Object paths and metadata can reveal business-sensitive names. Do not upload table-row contents. The Inspector is designed to read metadata and list versions rather than read Parquet row data, but the permissions you grant and the contents of metadata determine what is observable.</li>
      <li><strong>Billing records:</strong> plan, subscription status, invoice references, and business/tax details needed for billing. Checkout and payment-card handling are provided by the payment provider shown during checkout; Bergscope does not receive full card numbers.</li>
      <li><strong>Support and operational data:</strong> messages you send us, service logs, security events, rate-limit events, and basic request/device information needed to operate and protect the service. If you submit the contact form, your message and contact details are sent to Resend for delivery to Bergscope’s support inbox. If you opt in to monitor-alert email, Resend receives your account email address and a notification containing the alert category, workspace name, observation time, and workspace link; object paths and source metadata are excluded.</li>
      <li><strong>Optional analytics:</strong> if you choose “Allow analytics,” Google Analytics receives page views and product-usage events, plus technical identifiers under its own terms. Events may include a public sandbox scenario and aggregate scan duration/count, export format, report-verification outcome, successful workspace creation, accepted workspace evidence runs with an indicator for Bergscope’s synthetic sample bundle, completed non-synthetic workspace reports, scheduled-monitor connector type, checkout plan/provider, and a successful contact submission with only its fixed topic choice. Contact names, email addresses, company names, and message text are not included in the contact event. We do not include report fingerprints, object paths, email addresses, workspace IDs, or scan inputs in these custom events. If you reject or have not chosen, the analytics tag and these events are not sent.</li>
    </ul>

    <h2>How we use information</h2>
    <p>We use information to provide scans, workspaces, signed reports, authentication, customer support, billing, service security, reliability, and product improvement. We do not sell personal information or use customer scan content to train general-purpose AI models.</p>

    <h2>Optional analytics and consent</h2>
    <p>With analytics consent, recognized launch links can store their channel label in the current tab’s session storage. If you submit a contact inquiry, that label is included in the support message to help us understand which channels bring inquiries. We do not store the full link or arbitrary query values for this purpose.</p>
    <p>Google Analytics is loaded only after you select “Allow analytics.” Until you choose, and after you reject analytics, the GA4 script is not loaded and analytics events are not sent. Your choice is stored in this browser. You can change it using “Privacy settings” in the footer. The consent choice does not affect essential sign-in or security storage.</p>

    <h2>Where data goes</h2>
    <p>The production web application runs on Hostinger infrastructure, with PostgreSQL provided by Neon and Redis by Upstash. Depending on the feature you use, information may also be processed by Google Analytics (only after opt-in), GitHub (if you choose GitHub sign-in), Resend (support email and monitor-alert email if you opt in), and Dodo Payments (checkout and billing). Customer-controlled AWS or MinIO storage is accessed only for a scan you initiate and within its configured scope. These providers may process information in different countries under their own terms and privacy notices; the region depends on the provider configuration and feature used. We do not promise that data remains in a particular country unless a written agreement says so.</p>

    <h2>Workspace feedback</h2>
    <p>Feedback on an evidence run is linked to the submitting account and stored with the workspace. It is private by default. If you choose to share it, workspace administrators can read your message and rating. You can change sharing or delete your feedback from the run. Deleting the run also removes its linked feedback.</p>
    <h2>Retention and deletion</h2>
    <p>Workspace owners and administrators can permanently delete completed or failed evidence runs from the workspace. Deleting a run removes its uploaded bundle, report, and linked workspace review, alert, and monitor-snapshot history. A limited usage or activity record may remain without the report, bundle, or run identifier. Deleting a customer scan does not refund its charged monthly allowance; Bergscope’s exact official synthetic sample bundles do not consume a run allowance. These records are deleted when the workspace is deleted. If a report fingerprint was published, its public verification receipt remains available and contains the fingerprint and signing details, not the uploaded bundle. Downloaded copies cannot be recalled. Active runs cannot be deleted until they finish. You may also request account or other data deletion at <a href="mailto:hello@bergscope.com">hello@bergscope.com</a>; we will verify the request and explain any records that must be retained. Account, workspace, and billing records remain subject to the retention needs described above and applicable legal/accounting obligations.</p>

    <h2>Security and international processing</h2>
    <p>We use access controls, hashed credentials, scoped workspace authorization, encrypted transport, and read-only cloud-access patterns. No internet service can promise absolute security. Providers may process information in countries other than yours; applicable safeguards and legal rights depend on your location and the provider involved.</p>

    <h2>Your choices and rights</h2>
    <p>You can reject optional analytics, change that choice through “Privacy settings” in the footer, and contact us to request access, correction, deletion, or other rights available under applicable law. To protect your account, we may ask for information needed to verify a request before acting. India’s Digital Personal Data Protection Act, 2023 has phased commencement under the Government’s 13 November 2025 notification: the provisions listed for the first phase commenced on that date; section 6(9) and section 27(1)(d) commenced on 13 November 2026; and the main data-processing provisions in sections 3–17 and other listed provisions are scheduled for 13 May 2027. We will apply the provisions in force at the time and update this notice as additional provisions take effect. You may also complain to the authority with jurisdiction where applicable. See the <a href="https://www.meity.gov.in/static/uploads/2025/11/c56ceae6c383460ca69577428d36828b.pdf" target="_blank" rel="noreferrer">official commencement notification</a>.</p>

    <h2>Children and changes</h2>
    <p>Bergscope is a business service and is not directed to children. We may update this notice as the service or legal requirements change; the date above identifies the current version.</p>
  </article>;
}
