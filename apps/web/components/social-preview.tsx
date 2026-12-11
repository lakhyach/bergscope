import { ImageResponse } from "next/og";

type SocialPreviewProps = { theme: "light" | "dark" };

export function socialPreview(theme: SocialPreviewProps["theme"]) {
  const dark = theme === "dark";
  const foreground = dark ? "#f9f7ff" : "#17132f";
  const muted = dark ? "#cfc7e8" : "#514b69";
  const accent = "#6840e8";

  return new ImageResponse(
    <div
      style={{
        width: 1200,
        height: 630,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "72px 96px",
        boxSizing: "border-box",
        color: foreground,
        backgroundColor: dark ? "#15112c" : "#fbfaff",
        background: dark
          ? "radial-gradient(ellipse at 82% 8%, #3e2a78 0%, #211744 40%, #15112c 82%)"
          : "radial-gradient(ellipse at 86% 8%, #ddd2ff 0%, #f4f1ff 34%, #ffffff 82%)",
        fontFamily: "Arial, Helvetica, sans-serif",
      }}
    >
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 38, maxWidth: "100%" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 20, maxWidth: "100%" }}>
          <svg width="72" height="72" viewBox="0 0 40 40" fill="none" aria-hidden="true">
            <path d="M8 6.5h13.5c6.3 0 9.7 2.7 9.7 7.1 0 3.7-2.7 5.9-7.1 6.4 5.5.3 8.9 2.9 8.9 7.1 0 4.8-3.8 7.4-10.7 7.4H8V6.5Z" stroke={accent} strokeWidth="2.1" strokeLinejoin="round" />
            <path d="M14 12.5v8h7.1c3.5 0 5.2-1.4 5.2-4s-1.9-4-5.6-4H14Zm0 13v3.8h8.2c3.5 0 5.3-.7 5.3-2.4 0-.9-.7-1.4-2.1-1.4H14Z" stroke={accent} strokeWidth="2.1" strokeLinejoin="round" />
            <path d="M5 10v21" stroke={accent} strokeWidth="2.1" strokeLinecap="round" />
          </svg>
          <span style={{ display: "flex", whiteSpace: "nowrap", fontSize: 62, fontWeight: 700, letterSpacing: -2.6, lineHeight: 1 }}>
            <span>Berg</span><span style={{ color: dark ? "#c4bbec" : "#716c88", fontWeight: 400 }}>scope</span>
          </span>
        </div>
        <div style={{ display: "flex", justifyContent: "center", maxWidth: 920, color: muted, fontSize: 34, lineHeight: 1.3, letterSpacing: -0.45, textAlign: "center" }}>
          Read-only evidence for Iceberg storage.
        </div>
      </div>
    </div>,
    { width: 1200, height: 630 },
  );
}
