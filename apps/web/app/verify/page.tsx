import type { Metadata } from "next";
import { BadgeCheck, Fingerprint } from "lucide-react";
import { VerifyForm } from "@/components/verify-form";
export const metadata: Metadata = { title: "Verify an audit report", description: "Check a Bergscope report signature or review packet consistency, or look up a published fingerprint receipt.", alternates: { canonical: "/verify" } };
export default function Page() {
  return <section className="shell inner-page utility-page utility-verifier">
    <header className="utility-heading">
      <div><p className="eyebrow"><BadgeCheck size={14}/> PUBLIC VERIFIER</p><h1>Verify a report.</h1>
        <p className="page-intro">Validate a signed JSON report or review packet, or look up a published SHA-256 receipt. Version 1.1 review packets also authenticate the exported history against the packet issuer key. Older packets only link review records to the report.</p>
      </div>
      <aside className="utility-stamp"><span><Fingerprint size={16}/> INDEPENDENT CHECK</span><strong>Two verification paths</strong><small>Validate a signature and timestamp, or look up a receipt fingerprint.</small></aside>
    </header>
    <VerifyForm/>
  </section>;
}
