"use client";

import { useEffect, useState } from "react";
import { CircleAlert } from "lucide-react";

export function ServiceStatusNotice() {
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let active = true;
    let retryTimer: number | undefined;
    const check = async () => {
      let failed = false;
      try {
        const response = await fetch("/api/health", { cache: "no-store" });
        failed = !response.ok;
      } catch {
        failed = true;
      }

      if (!active) return;
      setUnavailable(failed);
      if (failed) retryTimer = window.setTimeout(() => void check(), 60_000);
    };

    void check();
    const checkWhenVisible = () => {
      if (document.visibilityState === "visible") {
        if (retryTimer !== undefined) window.clearTimeout(retryTimer);
        void check();
      }
    };
    window.addEventListener("focus", checkWhenVisible);
    document.addEventListener("visibilitychange", checkWhenVisible);
    return () => {
      active = false;
      window.removeEventListener("focus", checkWhenVisible);
      document.removeEventListener("visibilitychange", checkWhenVisible);
      if (retryTimer !== undefined) window.clearTimeout(retryTimer);
    };
  }, []);

  if (!unavailable) return null;

  return <div className="service-status-notice" role="status" aria-live="polite">
    <CircleAlert size={16} aria-hidden="true" />
    <p><strong>Workspace actions are temporarily unavailable.</strong> Public docs and sample reports remain available. Please try again shortly.</p>
  </div>;
}
