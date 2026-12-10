import { ImageResponse } from "next/og";
import { scenarios } from "@/lib/report";

export async function GET(_request: Request, { params }: { params: Promise<{ scenario: string }> }) {
  const slug = (await params).scenario;
  const item = scenarios.find(scenario => scenario.id === slug);
  if (!item) return new Response("Sample not found", { status: 404 });
  return new ImageResponse(<div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column",
    justifyContent: "space-between", padding: 66, color: "#edf8ed", background: "#112d28", fontFamily: "sans-serif" }}>
    <div style={{ display: "flex", color: "#d8f49b", fontSize: 27 }}>BERGSCOPE / SYNTHETIC AUDIT</div>
    <div style={{ display: "flex", flexDirection: "column" }}><div style={{ fontSize: 98, fontWeight: 700 }}>{item.title}</div>
      <div style={{ fontSize: 32, marginTop: 24, color: "#bed2c4" }}>{item.description}</div></div>
    <div style={{ display: "flex", fontSize: 24, color: "#d8f49b" }}>METADATA · OBJECT VERSIONS · SIGNED EVIDENCE</div>
  </div>, { width: 1200, height: 630 });
}
