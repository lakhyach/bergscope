"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { usePathname } from "next/navigation";
import { captureCampaign } from "@/lib/analytics";

const CONSENT_KEY = "bergscope.analytics-consent.v1";

declare global {
  interface Window {
    dataLayer: IArguments[];
    gtag?: (...args: unknown[]) => void;
  }
}

function readChoice(): "accepted" | "rejected" | null {
  try {
    const value = window.localStorage.getItem(CONSENT_KEY);
    return value === "accepted" || value === "rejected" ? value : null;
  } catch {
    return null;
  }
}

function subscribe(callback: () => void) {
  window.addEventListener("bergscope-analytics-consent", callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener("bergscope-analytics-consent", callback);
    window.removeEventListener("storage", callback);
  };
}

export function AnalyticsConsent({ measurementId }: { measurementId?: string }) {
  const choice = useSyncExternalStore(subscribe, readChoice, () => null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const pathname = usePathname();
  const lastPage = useRef<string | null>(null);

  useEffect(() => {
    captureCampaign();
  }, [choice, pathname]);

  useEffect(() => {
    const openPreferences = (event: MouseEvent) => {
      if (event.target instanceof Element && event.target.closest("[data-open-analytics-preferences]")) {
        setSettingsOpen(true);
      }
    };
    document.addEventListener("click", openPreferences, true);
    return () => document.removeEventListener("click", openPreferences, true);
  }, []);

  useEffect(() => {
    if (!measurementId) return;
    const gaDisabled = window as unknown as Record<string, unknown>;
    const disableFlag = `ga-disable-${measurementId}`;
    if (choice !== "accepted") {
      gaDisabled[disableFlag] = true;
      lastPage.current = null;
      document.getElementById("bergscope-gtag")?.remove();
      return;
    }
    gaDisabled[disableFlag] = false;
    if (document.getElementById("bergscope-gtag")) return;
    window.dataLayer = window.dataLayer || [];
    // Google Tag expects the Arguments objects used by its standard snippet.
    // Pushing a rest-parameter array can leave the queue empty and suppress page_view.
    // eslint-disable-next-line prefer-rest-params -- required by Google's dataLayer bootstrap contract
    window.gtag = window.gtag || function gtag() { window.dataLayer.push(arguments); };
    window.gtag("js", new Date());
    window.gtag("config", measurementId, { anonymize_ip: true, send_page_view: false,
      page_location: window.location.origin + window.location.pathname, page_referrer: "" });
    const script = document.createElement("script");
    script.id = "bergscope-gtag";
    script.async = true;
    script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(measurementId)}`;
    document.head.appendChild(script);
  }, [choice, measurementId]);

  useEffect(() => {
    if (!measurementId || choice !== "accepted" || !pathname || lastPage.current === pathname || !window.gtag) return;
    const previous = lastPage.current;
    lastPage.current = pathname;
    // Exclude query strings and fragments, which can contain account or reset tokens.
    window.gtag("event", "page_view", { page_path: pathname, page_location: window.location.origin + pathname,
      page_referrer: previous ? window.location.origin + previous : "" });
  }, [choice, measurementId, pathname]);

  function choose(value: "accepted" | "rejected") {
    try {
      window.localStorage.setItem(CONSENT_KEY, value);
    } catch {
      // The choice still applies for this page view when browser storage is disabled.
    }
    window.dispatchEvent(new Event("bergscope-analytics-consent"));
    setSettingsOpen(false);
  }

  return <>
    {(Boolean(measurementId) && choice === null) || settingsOpen ? <aside className="consent-panel" aria-label="Privacy and analytics settings" aria-live="polite">
      <div><strong>{settingsOpen ? "Privacy settings" : "Your privacy choices"}</strong>
        <p>Essential storage keeps sign-in and security working. {measurementId ? "Optional Google Analytics helps us understand aggregate site use. Analytics stays off unless you allow it." : "Google Analytics is not currently configured for this site."} Read the <a href="/cookies">cookies notice</a> and <a href="/privacy">privacy notice</a>.</p>
      </div>
      <div className="consent-actions">
        <button type="button" className="button outline" onClick={() => choose("rejected")}>Reject optional</button>
        <button type="button" className="button solid" onClick={() => choose("accepted")}>Allow analytics</button>
      </div>
    </aside> : null}
  </>;
}
