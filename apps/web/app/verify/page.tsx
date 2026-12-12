import type { Metadata } from "next";
import { BadgeCheck, Fingerprint } from "lucide-react";
import { VerifyForm } from "@/components/verify-form";
export const metadata: Metadata = { title: "Verify an audit report", description: "Check a Bergscope workpaper’s signature and fingerprint or look up a published receipt without exposing report contents.", alternates: { canonical: "/verify" } };
export default function Page() {
  return <section className="shell inner-page utility-page utility-verifier">
    <header className="utility-heading">
      <div><p className="eyebrow"><BadgeCheck size={14}/> PUBLIC VERIFIER</p><h1>Verify a report.</h1>
        <p className="page-intro">Validate an exported JSON envelope or look up its published SHA-256 receipt. Receipt lookup reveals the fingerprint and timestamps, never report contents.</p>
      </div>
      <aside className="utility-stamp"><span><Fingerprint size={16}/> INDEPENDENT CHECK</span><strong>Two verification paths</strong><small>Validate a signature and timestamp, or look up a receipt fingerprint.</small></aside>
    </header>
    <VerifyForm/>
  </section>;
}
