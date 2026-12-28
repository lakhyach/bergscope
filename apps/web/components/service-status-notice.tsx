"use client";

import { useEffect, useState } from "react";
import { CircleAlert } from "lucide-react";

export function ServiceStatusNotice() {
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        const response = await fetch("/api/health", { cache: "no-store" });
        if (active) setUnavailable(!response.ok);
      } catch {
        if (active) setUnavailable(false);
      }
    };

    void check();
    const interval = window.setInterval(() => void check(), 60_000);
    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, []);

  if (!unavailable) return null;

  return <div className="service-status-notice" role="status" aria-live="polite">
    <CircleAlert size={16} aria-hidden="true" />
    <p><strong>Workspace actions are temporarily unavailable.</strong> Public docs and sample reports remain available. Please try again shortly.</p>
  </div>;
}
