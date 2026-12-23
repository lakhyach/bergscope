import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone",
  // Allow isolated verification builds without interrupting a running local app.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  poweredByHeader: false,
  async redirects() {
    return [
      { source: "/reviews", destination: "/workspace#page=reports", permanent: true },
      { source: "/alerts", destination: "/workspace#page=alerts", permanent: true },
      { source: "/monitors", destination: "/workspace#page=monitor", permanent: true },
      { source: "/scans", destination: "/workspace#page=runs", permanent: true },
      { source: "/scans/bundle", destination: "/workspace#page=runs", permanent: true },
    ];
  },
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Strict-Transport-Security", value: "max-age=31536000" },
        { key: "Content-Security-Policy", value: "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
      ],
    }];
  },
};

export default config;
