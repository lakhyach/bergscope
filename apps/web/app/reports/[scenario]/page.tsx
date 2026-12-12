import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { Sandbox } from "@/components/sandbox";
import { scenarios } from "@/lib/report";

type Props = { params: Promise<{ scenario: string }> };
export function generateStaticParams() { return scenarios.map(item => ({ scenario: item.id })); }
export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const slug = (await params).scenario;
  const example = scenarios.find(item => item.id === slug);
  return { title: (example?.title ?? "Sample") + " audit workpaper",
    description: example?.description, alternates: { canonical: "/reports/" + slug }, openGraph: { images: ["/og/" + slug] } };
}

export default async function Page({ params }: Props) {
  const slug = (await params).scenario;
  const scenario = scenarios.find(item => item.id === slug);
  if (!scenario) notFound();
  return <section className="shell inner-page">
    <p className="eyebrow">SYNTHETIC AUDIT REPORT</p><h1>{scenario.title}</h1>
    <p className="sample-description">{scenario.description} Inspect the signed report, file-level graph, and deletion checks from the live synthetic scenario.</p>
    <Sandbox initial={scenario.id} autoRun/>
    <p className="inline-note"><a href={"/api/demo/" + scenario.id + "/export/pdf"}>Download executive PDF</a> · <a href={"/api/demo/" + scenario.id + "/bundle"}>Download replay fixture</a></p>
  </section>;
}
