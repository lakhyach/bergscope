// Capture public product illustrations in an isolated browser using synthetic data only.
// Run with the web app available at GALLERY_ORIGIN (default http://localhost:3297).
import { chromium } from "../apps/web/node_modules/@playwright/test/index.mjs";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import sharp from "../apps/web/node_modules/sharp/dist/index.mjs";

const origin = process.env.GALLERY_ORIGIN ?? "http://localhost:3297";
const output = resolve("apps/web/public/product");
const response = await fetch("https://bergscope.com/api/demo/polaris/export/json");
if (!response.ok) throw new Error("Public synthetic report unavailable");
const report = await response.json();
if (report.payload.source !== "Synthetic sandbox") throw new Error("Expected synthetic evidence");
const id = "00000000-0000-4000-8000-000000000001";
const run = { id, kind: "bundle", source: "Synthetic sandbox", status: "completed",
  created_at: "2026-12-15T12:00:00Z", changed_at: "2026-12-15T12:00:02Z",
  captured_at: report.payload.capturedAt, scope: report.payload.scope,
  fingerprint: report.fingerprint, summary: report.payload.summary };
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1536, height: 900 }, deviceScaleFactor: 1,
    reducedMotion: "reduce", timezoneId: "UTC", locale: "en-US" });
  await page.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname.replace(/^\/api\//, "");
    let body = [];
    if (path === "auth/me") body = { email: "example@example.test",
      workspaces: [{ id, name: "Example workspace", role: "owner" }] };
    else if (path.endsWith("/scans/activity")) body = [];
    else if (path.endsWith("/scans")) body = [run];
    else if (path.endsWith("/scans/" + id)) body = { status: "completed", report };
    else if (path.endsWith("/dashboard/summary")) body = {
      runs: { retained: 1, completed: 1, failed: 0 }, incidents: { active: 0, unacknowledged: 0 }, alertActivity: [] };
    else if (path.endsWith("/billing")) body = { account: null, runLimit: 3, usedRuns: 1,
      tableLimit: 1, monitorLimit: 1, providers: [], invoices: [], invoicesHaveMore: false, scope: null, profile: null };
    else if (path.endsWith("/analytics")) body = { events: [], timeToValueSeconds: null,
      activity: [], retention90Days: { active_days: 0, active_weeks: 0 } };
    else if (path.endsWith("/notification-preferences")) body = { email_alerts: false, email_configured: false };
    await route.fulfill({ json: body });
  });
  await page.goto(origin + "/workspace");
  // Keep browser/dev controls and the unrelated consent banner out of illustrations.
  await page.addStyleTag({ content: "nextjs-portal, .consent-panel { display: none !important; }" });
  await page.getByText("Synthetic sample evidence.", { exact: false }).waitFor();
  await mkdir(output, { recursive: true });
  const capture = async (name, selector) => {
    await page.locator(".ice").waitFor();
    await page.evaluate(() => document.fonts.ready);
    const png = selector
      ? await page.locator(selector).screenshot({ animations: "disabled" })
      : await page.screenshot({ animations: "disabled" });
    await sharp(png).webp({ quality: 88 }).toFile(resolve(output, "workspace-" + name + ".webp"));
  };
  await capture("overview");
  await page.getByRole("button", { name: "Expand view" }).click();
  await page.getByRole("dialog", { name: "Storage map" }).waitFor();
  await capture("storage-map");
  await page.getByRole("button", { name: "Close map" }).click();
  await page.getByRole("button", { name: "Findings", exact: true }).click();
  await page.getByText("Review the full evidence before cleanup.", { exact: false }).waitFor();
  await capture("evidence-summary", ".ice-summary");
  const screens = [
    ["runs", "Evidence runs", "Upload an offline bundle"],
    ["monitor", "Catalog monitors", "Connect a read-only scope"],
    ["alerts", "Alerts", "Monitor incidents"],
    ["reports", "Reports", "No pending reviews in this view."],
    ["keys", "API keys", "Key label"],
    ["team", "Team", "Team"],
    ["billing", "Billing", "Subscription"],
    ["settings", "Settings", "Onboarding & usage"],
  ];
  for (const [name, label, ready] of screens) {
    await page.getByRole("navigation", { name: "Workspace" }).getByRole("button", { name: label, exact: true }).click();
    await page.getByText(ready, { exact: true }).first().waitFor();
    if (name === "reports") await page.getByText("No pending reviews in this view.", { exact: true }).waitFor();
    await capture(name);
  }
} finally {
  await browser.close();
}
