import type { Metadata } from "next";
import { Workspace } from "@/components/workspace";
export const metadata: Metadata = { title: "Workspace", robots: { index: false } };
export default function Page() {
  return <section className="shell inner-page"><Workspace/></section>;
}
