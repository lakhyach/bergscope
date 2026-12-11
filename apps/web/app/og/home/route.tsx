import { ImageResponse } from "next/og";

function Mark() {
  return <svg width="74" height="74" viewBox="0 0 40 40" fill="none">
    <path d="M8 6.5h13.5c6.3 0 9.7 2.7 9.7 7.1 0 3.7-2.7 5.9-7.1 6.4 5.5.3 8.9 2.9 8.9 7.1 0 4.8-3.8 7.4-10.7 7.4H8V6.5Z" stroke="#8064ff" strokeWidth="2.1" strokeLinejoin="round"/>
    <path d="M14 12.5v8h7.1c3.5 0 5.2-1.4 5.2-4s-1.9-4-5.6-4H14Zm0 13v3.8h8.2c3.5 0 5.3-.7 5.3-2.4 0-.9-.7-1.4-2.1-1.4H14Z" stroke="#8064ff" strokeWidth="2.1" strokeLinejoin="round"/>
    <path d="M5 10v21" stroke="#8064ff" strokeWidth="2.1" strokeLinecap="round"/>
  </svg>;
}

export async function GET() {
  return new ImageResponse(<div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 34, color: "#17132f", background: "radial-gradient(circle at 88% 8%, #ddd2ff 0, #f4f1ff 30%, #ffffff 78%)", fontFamily: "sans-serif" }}>
    <div style={{ display: "flex", alignItems: "center", gap: 20 }}><Mark/><span style={{ fontSize: 58, fontWeight: 700, letterSpacing: -2.5 }}>Berg<span style={{ color: "#716c88", fontWeight: 400 }}>scope</span></span></div>
    <span style={{ color: "#514b69", fontSize: 34, letterSpacing: -0.5 }}>See what remains. Prove what was deleted.</span>
  </div>, { width: 1200, height: 630 });
}
