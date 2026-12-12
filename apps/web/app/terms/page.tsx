import type { Metadata } from "next";

export const metadata: Metadata = { title: "Terms of service", description: "Terms for using Bergscope's Iceberg storage and deletion evidence service.", alternates: { canonical: "/terms" } };

export default function TermsPage() {
  return <article className="shell inner-page trust-content legal-content">
    <p className="eyebrow">LEGAL · LAST UPDATED 12 DECEMBER 2026</p>
    <h1>Terms of service</h1>
    <p className="page-intro">These terms govern access to Bergscope, including the public tools, synthetic sandbox, workspace, CLI, and reports. By using the service, you agree to these terms.</p>
    <p><strong>Provider and contact.</strong> Bergscope is operated by Lakhyajit Changmai in India as an independent software service. For questions about these terms, write to <a href="mailto:hello@bergscope.com">hello@bergscope.com</a>. For a formal service or consumer grievance, see <a href="/grievance">Grievance redressal</a>. The legal and payment merchant shown on a Dodo Payments checkout or receipt is Dodo Payments, acting as merchant of record for that transaction; Bergscope remains responsible for operating the service described here.</p>
    <p>Bergscope is a software service delivered online. It does not ship physical goods; account access, scans, reports, support, and grievance handling are provided remotely through the website and the contact channel above.</p>

    <h2>What the service does</h2>
    <p>Bergscope analyzes Apache Iceberg metadata and observable object-storage versions to identify possible storage leaks and produce bounded deletion evidence. The public sandbox uses synthetic data. A report is an engineering observation of the scope, permissions, source data, and time stated in that report; it is not a legal opinion, certification, guarantee of complete deletion, or substitute for your own controls and audit.</p>

    <h2>Accounts and authorized use</h2>
    <p>Keep account credentials and API keys confidential, use accurate account information, and promptly revoke compromised keys. You must be authorized to provide any catalog, metadata bundle, inventory, or storage scope you submit. You are responsible for selecting and reviewing IAM permissions, validating scan scope, and complying with laws, contracts, retention duties, and third-party terms. Do not use the service to access systems or data without permission, interfere with the service, or upload malware, secrets, or table-row contents.</p>

    <h2>Customer data and reports</h2>
    <p>You retain rights to data you provide and reports generated from it. You grant Bergscope the limited permission needed to process those materials to provide, secure, and support the service. You are responsible for removing report contents and object paths from copies you share. Reports are signed evidence artifacts; their conclusions remain bounded by the source and permissions recorded in each report.</p>

    <h2>Plans, billing, and cancellation</h2>
    <p>Plan features, limits, price, taxes, billing currency, and renewal interval are shown at checkout. Dodo Payments processes the configured Bergscope subscriptions as merchant of record. A subscription renews according to the terms displayed at checkout until canceled. Use the subscription-management link in the Dodo receipt or contact <a href="mailto:hello@bergscope.com">hello@bergscope.com</a> for help locating it. Cancellation generally stops future renewals; any remaining access, refunds, or statutory rights are governed by the checkout terms, the <a href="/refund-policy">refund and cancellation policy</a>, and applicable law.</p>

    <h2>Availability and changes</h2>
    <p>The service is evolving. Features may be changed, limited, or discontinued, and no uptime commitment applies unless we separately agree to one in writing. We may suspend access to protect the service, investigate abuse, comply with law, or address a security incident. We will use reasonable efforts to provide notice when practical.</p>

    <h2>Intellectual property and third-party services</h2>
    <p>Bergscope and its software, branding, and documentation are protected by applicable intellectual-property rights. Apache Iceberg and other third-party marks belong to their respective owners; their mention does not imply endorsement. Open-source components remain subject to their own licenses.</p>

    <h2>Disclaimers and liability</h2>
    <p>To the extent permitted by law, the service is provided “as is” and “as available.” We do not warrant that a scan will identify every object, prove a legal standard, or prevent storage or retention errors. Nothing in these terms excludes liability or rights that cannot legally be excluded. To the extent permitted by law, Bergscope is not liable for indirect or consequential loss, or for decisions made solely from a report without independent review.</p>

    <h2>Term, governing law, and updates</h2>
    <p>You may stop using the service at any time and request account deletion as described in the <a href="/privacy">Privacy notice</a>. Mandatory consumer and data-protection rights remain unaffected. Any governing-law or dispute terms presented by the payment merchant apply to payment disputes; other disputes are subject to applicable law. We will post material changes here with an updated date.</p>
  </article>;
}

