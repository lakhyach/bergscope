import { ImageResponse } from "next/og";

function Mark() {
  return <svg width="66" height="66" viewBox="0 0 40 40" fill="none">
    <path d="M8 6.5h13.5c6.3 0 9.7 2.7 9.7 7.1 0 3.7-2.7 5.9-7.1 6.4 5.5.3 8.9 2.9 8.9 7.1 0 4.8-3.8 7.4-10.7 7.4H8V6.5Z" stroke="#8064ff" strokeWidth="2.1" strokeLinejoin="round"/>
    <path d="M14 12.5v8h7.1c3.5 0 5.2-1.4 5.2-4s-1.9-4-5.6-4H14Zm0 13v3.8h8.2c3.5 0 5.3-.7 5.3-2.4 0-.9-.7-1.4-2.1-1.4H14Z" stroke="#8064ff" strokeWidth="2.1" strokeLinejoin="round"/>
    <path d="M5 10v21" stroke="#8064ff" strokeWidth="2.1" strokeLinecap="round"/>
  </svg>;
}

export async function GET() {
  return new ImageResponse(<div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", padding: 66, color: "#f9f7ff", background: "radial-gradient(circle at 90% 5%, #493093 0, #211744 35%, #15112c 78%)", fontFamily: "sans-serif" }}>
    <div style={{ display: "flex", alignItems: "center", gap: 16 }}><Mark/><span style={{ fontSize: 37, fontWeight: 700, letterSpacing: -1.5 }}>Berg<span style={{ color: "#c4bbec", fontWeight: 400 }}>scope</span></span><span style={{ marginLeft: 22, border: "1px solid #7764ae", borderRadius: 22, padding: "9px 16px", color: "#cfc5ff", fontSize: 16, letterSpacing: 2 }}>INSPECTOR</span></div>
    <div style={{ display: "flex", flexDirection: "column", marginTop: 86, maxWidth: 1040 }}><span style={{ color: "#b8a3ff", fontSize: 20, letterSpacing: 4, fontWeight: 700 }}>ICEBERG METADATA → OBJECT VERSIONS</span><div style={{ display: "flex", flexDirection: "column", fontSize: 59, lineHeight: 1.1, fontWeight: 700, letterSpacing: -2, marginTop: 22 }}><span>Find hidden storage.</span><span>Review deletion claims.</span></div><span style={{ color: "#d0c9e5", fontSize: 25, lineHeight: 1.4, marginTop: 24 }}>Read-only scans, file lineage, and signed evidence with explicit scope limits.</span></div>
    <div style={{ display: "flex", marginTop: "auto", color: "#c8baff", fontSize: 18, letterSpacing: 2 }}>BOUNDED OBSERVATION <span style={{ margin: "0 14px", color: "#786aa0" }}>·</span> REPLAYABLE REPORTS <span style={{ margin: "0 14px", color: "#786aa0" }}>·</span> BERGSCOPE.COM</div>
  </div>, { width: 1200, height: 630 });
}
