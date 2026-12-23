import type { Metadata } from "next";

export const metadata: Metadata = { title: "Cookies and analytics", description: "Bergscope's essential browser storage and optional Google Analytics choices.", alternates: { canonical: "/cookies" } };

export default function CookiesPage() {
  return <article className="shell inner-page trust-content legal-content">
    <p className="eyebrow">PRIVACY · LAST UPDATED 15 DECEMBER 2026</p>
    <h1>Cookies and analytics</h1>
    <p className="page-intro">Bergscope uses essential browser storage for sign-in and security. Optional analytics is off until you choose to allow it.</p>
    <p><strong>Privacy contact.</strong> For questions about cookies or analytics, contact <a href="mailto:hello@bergscope.com">hello@bergscope.com</a>.</p>
    <h2>Essential storage</h2>
    <p>When you sign in, the service sets the HttpOnly <code>ledger_session</code> cookie for up to 14 days to maintain your session. During GitHub OAuth sign-in, short-lived HttpOnly state, verifier, and (for signup) legal-acceptance cookies are used for up to 10 minutes, then cleared. Cookies are marked Secure on the HTTPS production site and use SameSite=Lax. These are required for account features.</p>
    <h2>Optional Google Analytics</h2>
    <p>If you select “Allow analytics,” the site loads Google Analytics 4 to measure visits and product interactions. Events may include a public sandbox scenario and aggregate results, export format, verification outcome, successful workspace creation, accepted workspace evidence runs with an indicator for Bergscope’s synthetic sample bundle, completed non-synthetic workspace reports, scheduled-monitor connector type, checkout plan/provider, and a successful contact submission with only its fixed topic choice. Contact names, email addresses, company names, and message text are excluded from the contact event. These custom events also exclude report fingerprints, object paths, workspace IDs, and scan inputs. If you reject or have not made a choice, the analytics script is not loaded and these events are not sent. Google Analytics may set first-party analytics cookies and process technical identifiers and request information under Google’s privacy terms.</p>
    <h2>Change your choice</h2>
    <p>With analytics consent, launch links may store a recognized campaign source in session storage for the current tab. If you submit the contact form, that source is included in the message. On workspace signup, the source is recorded with the workspace to measure acquisition. GitHub signup uses an additional short-lived HttpOnly cookie, cleared after the callback or within 10 minutes. Full URLs and arbitrary query values are not stored. Rejecting analytics clears this source on the next page update.</p>
    <p>Use “Privacy settings” in the footer at any time to allow or reject optional analytics. Your choice is stored in this browser's local storage. Clearing browser storage resets the choice.</p>
  </article>;
}
