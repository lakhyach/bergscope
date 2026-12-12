import type { Metadata } from "next";

export const metadata: Metadata = { title: "Cookies and analytics", description: "Bergscope's essential browser storage and optional Google Analytics choices.", alternates: { canonical: "/cookies" } };

export default function CookiesPage() {
  return <article className="shell inner-page trust-content legal-content">
    <p className="eyebrow">PRIVACY · LAST UPDATED 12 DECEMBER 2026</p>
    <h1>Cookies and analytics</h1>
    <p className="page-intro">Bergscope uses essential browser storage for sign-in and security. Optional analytics is off until you choose to allow it.</p>
    <h2>Essential storage</h2>
    <p>When you sign in or use a workspace, the service sets a secure, HttpOnly session cookie to maintain your authenticated session. OAuth sign-in also uses short-lived state cookies to protect the sign-in flow. These are required for the service and cannot be disabled while using account features.</p>
    <h2>Optional Google Analytics</h2>
    <p>If you select “Allow analytics,” the site loads Google Analytics 4 to measure visits and product interactions. Events may include a public sandbox scenario and aggregate results, export format, verification outcome, successful workspace creation, checkout plan/provider, and a successful contact submission with only its fixed topic choice. Contact names, email addresses, company names, and message text are excluded from the contact event. These custom events also exclude report fingerprints, object paths, workspace IDs, and scan inputs. If you reject or have not made a choice, the analytics script is not loaded and these events are not sent. Google may process technical identifiers and request information under its own privacy terms.</p>
    <h2>Change your choice</h2>
    <p>Use “Privacy settings” in the footer at any time to allow or reject optional analytics. Your choice is stored in this browser's local storage. Clearing browser storage resets the choice.</p>
  </article>;
}
