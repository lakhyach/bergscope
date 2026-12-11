import type { Metadata } from "next";
import { Workspace } from "@/components/workspace";
export const metadata: Metadata = { title: "Workspace", robots: { index: false } };
export default async function Page({ searchParams }: { searchParams: Promise<{ signup?: string }> }) {
  const { signup } = await searchParams;
  return <section className="shell inner-page auth-page"><Workspace initialSignup={signup === "1"}/></section>;
}
