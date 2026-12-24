import type { Metadata } from "next";
import { Calculator as CalculatorIcon, ShieldCheck } from "lucide-react";
import { Calculator } from "@/components/calculator";

export const metadata: Metadata = { title: "Iceberg orphan and S3 storage leak calculator",
  description: "Estimate monthly S3 storage costs from orphaned Iceberg files and noncurrent object versions.",
  alternates: { canonical: "/calculator" } };
export default function Page() {
  return <section className="shell inner-page utility-page utility-calculator">
    <header className="utility-heading">
      <div><p className="eyebrow"><CalculatorIcon size={14}/> FREE COST CALCULATOR</p>
        <h1>Iceberg Orphan &amp;<br/> S3 Leak Cost Calculator</h1>
        <p className="page-intro">Use measured object sizes and your contracted storage rate to estimate recurring charges from unreferenced files.</p>
      </div>
      <aside className="utility-stamp"><span><ShieldCheck size={16}/> PRIVATE BY DEFAULT</span><strong>Estimate locally</strong><small>Inputs stay in this browser. No cloud connection is required.</small></aside>
    </header>
    <Calculator/>
  </section>;
}
