import type { Metadata } from "next";
import { Workspace } from "@/components/workspace";
export const metadata: Metadata = { title: "Workspace", robots: { index: false } };
export default async function Page({ searchParams }: { searchParams: Promise<{ signup?: string; plan?: string; billing?: string }> }) {
  const { signup, plan, billing } = await searchParams;
  const initialPlan = plan === "design_partner" || plan === "platform" || plan === "enterprise" ? plan : undefined;
  const billingReturn = billing === "return" || billing === "cancel" ? billing : undefined;
  return <section className="shell inner-page auth-page"><Workspace initialSignup={signup === "1"} initialPlan={initialPlan} billingReturn={billingReturn}/></section>;
}
