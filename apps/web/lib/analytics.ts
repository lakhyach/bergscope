const CONSENT_KEY = "bergscope.analytics-consent.v1";

type AnalyticsValue = string | number | boolean;

export function trackAnalyticsEvent(name: string, params: Record<string, AnalyticsValue> = {}) {
  if (typeof window === "undefined") return;
  try {
    if (window.localStorage.getItem(CONSENT_KEY) !== "accepted") return;
  } catch {
    return;
  }
  window.gtag?.("event", name, params);
}
