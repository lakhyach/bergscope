"use client";

import { useEffect, useState, useSyncExternalStore } from "react";

const CONSENT_KEY = "bergscope.analytics-consent.v1";

declare global {
  interface Window {
    dataLayer: IArguments[];
    gtag?: (...args: unknown[]) => void;
  }
}

function readChoice(): "accepted" | "rejected" | null {
  const value = window.localStorage.getItem(CONSENT_KEY);
  return value === "accepted" || value === "rejected" ? value : null;
}

function subscribe(callback: () => void) {
  window.addEventListener("bergscope-analytics-consent", callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener("bergscope-analytics-consent", callback);
    window.removeEventListener("storage", callback);
  };
}

export function AnalyticsConsent({ measurementId }: { measurementId: string }) {
  const choice = useSyncExternalStore(subscribe, readChoice, () => null);
  const [settingsOpen, setSettingsOpen] = useState(false);

  useEffect(() => {
    const openPreferences = () => setSettingsOpen(true);
    document.querySelectorAll("[data-open-analytics-preferences]").forEach((button) => {
      button.addEventListener("click", openPreferences);
    });
    return () => document.querySelectorAll("[data-open-analytics-preferences]").forEach((button) => {
      button.removeEventListener("click", openPreferences);
    });
  }, []);

  useEffect(() => {
    if (choice !== "accepted" || document.getElementById("bergscope-gtag")) return;
    window.dataLayer = window.dataLayer || [];
    // Google Tag expects the Arguments objects used by its standard snippet.
    // Pushing a rest-parameter array can leave the queue empty and suppress page_view.
    // eslint-disable-next-line prefer-rest-params -- required by Google's dataLayer bootstrap contract
    window.gtag = window.gtag || function gtag() { window.dataLayer.push(arguments); };
    window.gtag("js", new Date());
    window.gtag("config", measurementId, { anonymize_ip: true });
    const script = document.createElement("script");
    script.id = "bergscope-gtag";
    script.async = true;
    script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(measurementId)}`;
    document.head.appendChild(script);
  }, [choice, measurementId]);

  function choose(value: "accepted" | "rejected") {
    window.localStorage.setItem(CONSENT_KEY, value);
    window.dispatchEvent(new Event("bergscope-analytics-consent"));
    setSettingsOpen(false);
  }

  return <>
    {choice === null || settingsOpen ? <aside className="consent-panel" aria-label="Privacy and analytics settings" aria-live="polite">
      <div><strong>{settingsOpen ? "Privacy settings" : "Your privacy choices"}</strong>
        <p>Essential storage keeps sign-in and security working. Optional Google Analytics helps us understand aggregate site use. Analytics stays off unless you allow it. Read the <a href="/cookies">cookies notice</a> and <a href="/privacy">privacy notice</a>.</p>
      </div>
      <div className="consent-actions">
        <button type="button" className="button outline" onClick={() => choose("rejected")}>Reject optional</button>
        <button type="button" className="button solid" onClick={() => choose("accepted")}>Allow analytics</button>
      </div>
    </aside> : null}
  </>;
}
