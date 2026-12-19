const CONSENT_KEY = "bergscope.analytics-consent.v1";
const CAMPAIGN_KEY = "bergscope.campaign.v1";
const launchSources = ["hn", "reddit", "iceberg", "producthunt", "x", "linkedin", "directories", "general"];

type AnalyticsValue = string | number | boolean;

// Store only recognized campaign labels, never the full URL or arbitrary query values.
export function captureCampaign() {
  try {
    if (window.localStorage.getItem(CONSENT_KEY) !== "accepted") {
      window.sessionStorage.removeItem(CAMPAIGN_KEY);
      return;
    }
    const params = new URLSearchParams(window.location.search);
    const source = params.get("utm_source");
    if (source && launchSources.includes(source) && params.get("utm_medium") === "community" &&
      params.get("utm_campaign") === "launch") {
      window.sessionStorage.setItem(CAMPAIGN_KEY, source);
    }
  } catch { /* Storage may be unavailable. */ }
}

export function campaignSource() {
  try {
    if (window.localStorage.getItem(CONSENT_KEY) !== "accepted") return undefined;
    const source = window.sessionStorage.getItem(CAMPAIGN_KEY);
    return source && launchSources.includes(source) ? source : undefined;
  } catch { return undefined; }
}

export function trackAnalyticsEvent(name: string, params: Record<string, AnalyticsValue> = {}) {
  if (typeof window === "undefined") return;
  try {
    if (window.localStorage.getItem(CONSENT_KEY) !== "accepted") return;
  } catch {
    return;
  }
  window.gtag?.("event", name, params);
}
