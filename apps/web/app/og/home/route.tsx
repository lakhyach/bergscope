import { ImageResponse } from "next/og";

function Mark() {
  return <svg width="74" height="74" viewBox="0 0 40 40" fill="none">
    <path d="M8 6.5h13.5c6.3 0 9.7 2.7 9.7 7.1 0 3.7-2.7 5.9-7.1 6.4 5.5.3 8.9 2.9 8.9 7.1 0 4.8-3.8 7.4-10.7 7.4H8V6.5Z" stroke="#8064ff" strokeWidth="2.1" strokeLinejoin="round"/>
    <path d="M14 12.5v8h7.1c3.5 0 5.2-1.4 5.2-4s-1.9-4-5.6-4H14Zm0 13v3.8h8.2c3.5 0 5.3-.7 5.3-2.4 0-.9-.7-1.4-2.1-1.4H14Z" stroke="#8064ff" strokeWidth="2.1" strokeLinejoin="round"/>
    <path d="M5 10v21" stroke="#8064ff" strokeWidth="2.1" strokeLinecap="round"/>
  </svg>;
}

export async function GET() {
  return new ImageResponse(<div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between", padding: 70, color: "#17132f", background: "radial-gradient(circle at 88% 8%, #ddd2ff 0, #f4f1ff 30%, #ffffff 78%)", fontFamily: "sans-serif" }}>
    <div style={{ display: "flex", alignItems: "center", gap: 20 }}><Mark/><span style={{ fontSize: 42, fontWeight: 700, letterSpacing: -2 }}>Berg<span style={{ color: "#716c88", fontWeight: 400 }}>scope</span></span></div>
    <div style={{ display: "flex", flexDirection: "column", maxWidth: 1000 }}><span style={{ color: "#5b3bd6", fontSize: 21, letterSpacing: 4, fontWeight: 700 }}>APACHE ICEBERG STORAGE ACCOUNTABILITY</span><div style={{ display: "flex", flexDirection: "column", fontSize: 62, lineHeight: 1.08, fontWeight: 700, letterSpacing: -2.5, marginTop: 24 }}><span>See what remains.</span><span>Prove what was deleted.</span></div><span style={{ color: "#514b69", fontSize: 27, lineHeight: 1.35, marginTop: 24 }}>Trace metadata to object versions with bounded, replayable evidence.</span></div>
    <div style={{ display: "flex", alignItems: "center", gap: 14, color: "#615b7b", fontSize: 19 }}><span style={{ width: 10, height: 10, borderRadius: 20, background: "#24a77a" }}/> READ-ONLY INSPECTION <span style={{ color: "#a9a2c3" }}>·</span> SIGNED WORKPAPERS <span style={{ color: "#a9a2c3" }}>·</span> BERGSCOPE.COM</div>
  </div>, { width: 1200, height: 630 });
}
