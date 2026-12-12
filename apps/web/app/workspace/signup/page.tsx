import type { Metadata } from "next";
import { Workspace } from "@/components/workspace";

export const metadata: Metadata = { title: "Create a workspace", robots: { index: false } };

export default async function SignupPage({ searchParams }: { searchParams: Promise<{ plan?: string }> }) {
  const { plan } = await searchParams;
  const initialPlan = plan === "design_partner" || plan === "platform" || plan === "enterprise" ? plan : undefined;
  return <section className="shell inner-page auth-page"><Workspace initialSignup initialPlan={initialPlan}/></section>;
}
