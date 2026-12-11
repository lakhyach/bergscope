import type { Metadata } from "next";
import { Workspace } from "@/components/workspace";

export const metadata: Metadata = { title: "Create a workspace", robots: { index: false } };

export default function SignupPage() {
  return <section className="shell inner-page auth-page"><Workspace initialSignup/></section>;
}
