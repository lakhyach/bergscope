import type { Metadata } from "next";
import { VerifyForm } from "@/components/verify-form";
export const metadata: Metadata = { title: "Verify an audit report" };
export default function Page() {
  return <section className="shell inner-page">
    <p className="eyebrow">PUBLIC VERIFIER</p><h1>Verify a report.</h1>
    <p className="page-intro">Check the signature and signed issuance time of an exported JSON envelope, or look up a published SHA-256 receipt. Receipt lookup does not expose report contents.</p>
    <VerifyForm/>
  </section>;
}
