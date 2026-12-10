import type { Metadata } from "next";
import { Calculator } from "@/components/calculator";

export const metadata: Metadata = { title: "Iceberg orphan and S3 storage leak calculator",
  description: "Estimate monthly S3 storage costs from orphaned Iceberg files and noncurrent object versions." };
export default function Page() {
  return <section className="shell inner-page">
    <p className="eyebrow">FREE COST CALCULATOR</p>
    <h1>Iceberg Orphan &amp;<br/>S3 Leak Cost Calculator</h1>
    <p className="page-intro">Use your measured object sizes and contracted storage rate to estimate the recurring charge for unreferenced files.</p>
    <Calculator/>
  </section>;
}
