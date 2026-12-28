import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";

test("report finding filters combine and reset", async ({ page }) => {
  await page.route("**/api/demo/polaris", async route => {
    await route.fulfill({ json: { fingerprint: "a".repeat(64), payload: {
      source: "Synthetic sandbox", verdict: "Inconclusive (Permission / Lifecycle Pending)",
      coverageIssues: [], proof: [], lineage: [], findings: [
        { path: "s3://lake/a", version: "1", bytes: 100, latest: false, category: "retained-version",
          storageClass: "STANDARD", eligibleEstimate: true, monthlyUsd: "1" },
        { path: "s3://lake/b", version: "2", bytes: 200, latest: false, category: "retained-version",
          storageClass: "GLACIER", eligibleEstimate: false, monthlyUsd: null },
      ], summary: { wastedBytes: 100, wastedGb: "0", monthlyUsd: "1", findings: 2, reachable: 0,
        objects: 2, versions: 2, proofTargets: 0, unpricedBytes: 0 },
    }}});
  });
  await page.goto("/#sandbox");
  await page.getByRole("button", { name: "Run scan" }).click();
  await page.getByLabel("Estimate status").selectOption("excluded");
  await expect(page.getByText("1 of 2 findings")).toBeVisible();
  await page.getByLabel("Storage class").selectOption("STANDARD");
  await expect(page.getByText("0 of 2 findings")).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByText("2 of 2 findings")).toBeVisible();
});

test("incident observation history loads source fingerprints and older pages", async ({ page }) => {
  const incident = { id: "incident", kind: "storage_leak", status: "open", occurrence_count: 51,
    first_seen_at: "2026-12-01T00:00:00Z", last_seen_at: "2026-12-02T00:00:00Z", latest_run_id: "run-0" };
  await page.route("**/api/**", async route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/auth/me")) {
      await route.fulfill({ json: { email: "test@example.test", workspaces: [{ id: "workspace", name: "Test", role: "member" }] } });
    } else if (url.pathname.endsWith("/alert-incidents")) {
      await route.fulfill({ json: [incident] });
    } else if (url.pathname.endsWith("/events")) {
      const offset = Number(url.searchParams.get("offset"));
      await route.fulfill({ json: Array.from({length: offset ? 1 : 51}, (_, i) => ({
        run_id: "run-" + (offset + i), kind: "storage_leak", created_at: incident.last_seen_at, fingerprint: "a".repeat(64),
      })) });
    } else if (url.pathname.endsWith("/dashboard/summary")) {
      await route.fulfill({ json: { runs: { retained: 0, completed: 0, failed: 0 }, alertActivity: [] } });
    } else await route.fulfill({ json: [] });
  });
  await page.goto("/workspace#page=alerts");
  await page.getByText("Source observation history").click();
  await expect(page.getByText("aaaaaaaaaaaa").first()).toBeVisible();
  await page.getByRole("button", { name: "Load older observations" }).click();
  await expect(page.getByRole("button", { name: "Open source run" })).toHaveCount(51);
});

test("capture changes distinguish verified comparisons from incompatible evidence", async ({ page }) => {
  const runs = [1, 2, 3].map(n => ({
    id: `run-${n}`, status: "completed", kind: "offline",
    created_at: `2026-12-0${n}T12:00:00Z`, captured_at: `2026-12-0${n}T12:00:00Z`,
  }));
  await page.route("**/api/**", async route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/auth/me")) {
      await route.fulfill({ json: { email: "test@example.test", workspaces: [{ id: "workspace", name: "Test", role: "member" }] } });
    } else if (url.pathname.endsWith("/compare")) {
      if (url.searchParams.get("after") === "run-3") {
        await route.fulfill({ status: 409, json: { detail: "Reports have incomplete coverage." } });
      } else {
        await route.fulfill({ json: { before: "a".repeat(64), after: "b".repeat(64),
          delta: { wastedBytes: 15, findings: 2 }, costComparison: { status: "partial_pricing" } } });
      }
    } else if (url.pathname.endsWith("/scans")) {
      await route.fulfill({ json: [...runs].reverse() });
    } else if (url.pathname.endsWith("/dashboard/summary")) {
      await route.fulfill({ json: { runs: { retained: 3, completed: 3, failed: 0 }, alertActivity: [] } });
    } else {
      await route.fulfill({ json: [] });
    }
  });
  await page.goto("/workspace#page=reports");
  await page.getByRole("button", { name: "Check capture changes" }).click();
  await expect(page.getByText("Candidate bytes change: 15", { exact: false })).toBeVisible();
  await expect(page.getByText("Not comparable. Reports have incomplete coverage.")).toBeVisible();
  await expect(page.getByText("Cost change unavailable", { exact: false })).toBeVisible();
  const [download] = await Promise.all([page.waitForEvent("download"),
    page.getByRole("button", { name: "Download capture changes CSV" }).click()]);
  const csv = (await readFile((await download.path())!)).toString();
  expect(csv).toContain('"baseline_fingerprint","later_fingerprint"');
  expect(csv).toContain("Not comparable");
  expect(csv).toContain("a".repeat(64));
});

test("workspace settings opens and exposes notification preferences", async ({ page }) => {
  await page.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/auth/me")) {
      await route.fulfill({ json: { email: "test@example.test", workspaces: [{ id: "workspace", name: "Test", role: "member" }] } });
    } else if (path.endsWith("/notification-preferences")) {
      await route.fulfill({ json: { email_alerts: false, email_configured: true } });
    } else if (path.endsWith("/dashboard/summary")) {
      await route.fulfill({ json: { runs: { retained: 0, completed: 0, failed: 0 }, alertActivity: [] } });
    } else if (/\/(scans|activity|monitors|alerts|alert-incidents|members)$/.test(path)) {
      await route.fulfill({ json: [] });
    } else {
      await route.fulfill({ status: 404, json: { detail: "Not available in test" } });
    }
  });
  await page.goto("/workspace#page=settings");
  await expect(page.getByRole("heading", { name: "Alert notifications" })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Email alerts for my account" })).toBeVisible();
});

test("workspace overview keeps synthetic practice out of customer evidence metrics", async ({ page }) => {
  const practice = {
    id: "practice-run", kind: "offline", status: "completed", source: "Synthetic sandbox",
    created_at: "2026-12-28T12:00:00Z", changed_at: "2026-12-28T12:00:01Z",
    summary: { observedBytes: 480_000_000_000, wastedBytes: 96_000_000_000, monthlyUsd: "2.06",
      findings: 3, versions: 12, tables: 1, coverageIssues: 0, snapshots: 1, unpricedBytes: 0,
      storageMix: { data: 400_000_000_000 }, referenceCounts: { metadata: 1, manifests: 2, data: 3 } },
  };
  const failedPractice = {
    id: "practice-failed-run", kind: "offline", status: "failed", source: "Synthetic sandbox",
    created_at: "2026-12-28T12:01:00Z", changed_at: "2026-12-28T12:01:01Z",
  };
  await page.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/auth/me")) {
      await route.fulfill({ json: { email: "practice@example.test", workspaces: [
        { id: "workspace", name: "Practice workspace", role: "owner" },
      ] } });
    } else if (path.endsWith("/dashboard/summary")) {
      await route.fulfill({ json: { runs: { retained: 0, completed: 0, failed: 0,
        practice_retained: 2, practice_completed: 1, practice_failed: 1 }, latestCustomerRun: null,
        incidents: { active: 0, unacknowledged: 0 }, alertActivity: [] } });
    } else if (path.endsWith("/scans/activity")) {
      await route.fulfill({ json: [] });
    } else if (path.endsWith("/scans")) {
      await route.fulfill({ json: [failedPractice, practice] });
    } else if (path.endsWith("/billing")) {
      await route.fulfill({ json: { account: { plan: "design_partner" }, runLimit: 3, usedRuns: 1 } });
    } else if (/\/(monitors|alerts|alert-incidents|members|invitations)$/.test(path)) {
      await route.fulfill({ json: [] });
    } else if (path.endsWith("/notification-preferences")) {
      await route.fulfill({ json: { email_alerts: false, email_configured: true } });
    } else {
      await route.fulfill({ status: 404, json: { detail: "Not available in test" } });
    }
  });

  await page.goto("/workspace#page=overview");
  await expect(page.getByText("Latest run · practice")).toBeVisible();
  await expect(page.getByText("2 synthetic practice runs excluded from customer evidence totals.")).toBeVisible();
  const failedMetric = page.locator(".ice-bottom span").filter({ hasText: "Failed runs" });
  await expect(failedMetric).toContainText("0");
  await expect(page.locator(".ice-totals strong")).toHaveText(["—", "—"]);
  await expect(page.getByText("480 GB", { exact: true })).toHaveCount(0);
  await expect(page.getByText("96 GB", { exact: true })).toHaveCount(0);
  await expect(page.getByText("$2.06", { exact: true })).toHaveCount(0);
});

test("AWS monitor scope builds a safe customer-run CLI handoff", async ({ page }) => {
  await page.route("**/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/auth/me")) {
      await route.fulfill({ json: { email: "owner@example.test", workspaces: [{ id: "workspace", name: "Test", role: "owner" }] } });
    } else if (path.endsWith("/dashboard/summary")) {
      await route.fulfill({ json: { runs: { retained: 0, completed: 0, failed: 0 }, alertActivity: [] } });
    } else if (/\/(scans|activity|monitors|alerts|alert-incidents|members)$/.test(path)) {
      await route.fulfill({ json: [] });
    } else {
      await route.fulfill({ status: 404, json: { detail: "Not available in test" } });
    }
  });
  await page.goto("/workspace#page=monitor");
  await page.getByLabel("Bucket", { exact: true }).fill("lake-bucket");
  await page.getByLabel("Literal prefix", { exact: true }).fill("warehouse/events");
  await page.getByLabel("Local AWS profile (optional)").fill("customer-review");
  await page.getByLabel("Current metadata S3 URIs (one per line)").fill("s3://lake-bucket/warehouse/events/metadata/v1.metadata.json");
  await page.getByLabel("Explicit target S3 URIs (optional, one per line)").fill("s3://lake-bucket/warehouse/events/data/file-1.parquet");
  await page.getByLabel("Other storage-class rates (optional JSON)").fill('{"STANDARD_IA":"0.0125"}');
  await page.getByLabel("I verified all table owners for this prefix are included.").check();
  await page.getByText("Run capture in your AWS environment").click();
  await page.getByRole("button", { name: "Build my CLI command" }).click();
  const command = page.locator(".cli-handoff-result pre");
  await expect(command).toContainText("--workspace 'workspace'");
  await expect(command).toContainText("--bucket 'lake-bucket'");
  await expect(command).toContainText("--profile 'customer-review'");
  await expect(command).toContainText("--targets ./bergscope-targets.txt");
  await expect(command).toContainText("--attest-complete");
  await expect(command).toContainText("--options ./bergscope-analysis-options.json");
  await expect(command).not.toContainText("BERGSCOPE_API_KEY");
  await expect(page.getByRole("button", { name: "Download analysis options" })).toBeVisible();
  const [optionsDownload] = await Promise.all([
    page.waitForEvent("download"), page.getByRole("button", { name: "Download analysis options" }).click(),
  ]);
  const optionsPath = await optionsDownload.path();
  expect(optionsPath).not.toBeNull();
  expect(JSON.parse((await readFile(optionsPath!)).toString())).toMatchObject({
    rates: { STANDARD: "0.023", STANDARD_IA: "0.0125" }, rate_unit: "GiB", lifecycle_pending: false,
  });
  const [targetDownload] = await Promise.all([
    page.waitForEvent("download"), page.getByRole("button", { name: "Download target list" }).click(),
  ]);
  const targetPath = await targetDownload.path();
  expect(targetPath).not.toBeNull();
  expect((await readFile(targetPath!)).toString()).toContain("s3://lake-bucket/warehouse/events/data/file-1.parquet");
});

test("review support link honors the requested contact topic", async ({ page }) => {
  await page.goto("/contact?topic=Workspace%20or%20billing%20support&context=evidence-review");
  await expect(page.getByLabel("How can we help?")).toHaveValue("Workspace or billing support");
  await expect(page.getByText("For review support, describe", { exact: false })).toBeVisible();
});

test("unknown contact topics are ignored", async ({ page }) => {
  await page.goto("/contact?topic=unknown");
  await expect(page.getByLabel("How can we help?")).toHaveValue("");
});

test("calculator restores shared scenarios and rejects out-of-range values", async ({ page }) => {
  await page.goto("/calculator?current=200&noncurrent=100&rate=0.02&recoverable=50");
  await expect(page.getByText("150 eligible GiB", { exact: false })).toBeVisible();
  await expect(page.locator(".calculator-result > strong")).toHaveText("$3.00 / month");
  await page.getByLabel("Plan", { exact: true }).selectOption("enterprise");
  await expect(page.getByText("versus $1,499.00", { exact: false })).toBeVisible();
  await page.getByLabel("Eligible for recovery (%)").fill("101");
  await expect(page.getByRole("button", { name: "Copy scenario link" })).toBeDisabled();
  await expect(page.getByText("Enter nonnegative values", { exact: false })).toBeVisible();
});

test("calculator passes an editable estimate to the review request", async ({ page }) => {
  await page.goto("/calculator?current=200&noncurrent=100&rate=0.02&recoverable=50");
  await expect(page.getByText("150 eligible GiB", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Discuss this estimate" }).click();
  await expect(page.getByLabel("How can we help?")).toHaveValue("Iceberg storage review");
  await expect(page.getByLabel("What are you working through?")).toHaveValue(/200 GiB.*\$3\.00\/month/);
  await page.getByLabel("What are you working through?").fill("Please review our specific storage scope.");
  await expect(page.getByLabel("What are you working through?")).toHaveValue("Please review our specific storage scope.");
});

test("calculator models review costs and restores the comparison horizon", async ({ page }) => {
  await page.goto("/calculator?current=100000&noncurrent=0&rate=0.02&recoverable=100&plan=platform&reviewCost=100&months=2");
  await expect(page.getByLabel("One-time review and cleanup cost (USD)")).toHaveValue("100");
  await expect(page.getByLabel("Comparison period (months)")).toHaveValue("2");
  await expect(page.getByText("Modeled net value over 2 months:", { exact: false })).toContainText("$2,902.00");
  await expect(page.getByText("The one-time cost is covered after approximately 1 whole month.")).toBeVisible();
  await page.getByLabel("Storage rate in USD per GiB-month").fill("0");
  await expect(page.getByText("The modeled monthly avoided charge does not exceed the subscription price.")).toBeVisible();
  await page.getByLabel("Comparison period (months)").fill("0");
  await expect(page.getByRole("button", { name: "Copy scenario link" })).toBeDisabled();
});

test("plan scope support opens the correct contact topic", async ({ page }) => {
  await page.goto("/contact?context=plan-scope");
  await expect(page.getByLabel("How can we help?")).toHaveValue("Workspace or billing support");
  await expect(page.getByText("Tell us which plan scope needs review", { exact: false })).toBeVisible();
});

test("evidence support includes a removable run reference", async ({ page }) => {
  const run = "12345678-1234-1234-1234-123456789abc";
  let message = "";
  await page.route("**/api/contact", async route => {
    message = (await route.request().postDataJSON()).message;
    await route.fulfill({ status: 202, json: { ok: true } });
  });
  await page.goto("/contact?context=evidence-review&run=" + run);
  await expect(page.getByText(run)).toBeVisible();
  await page.getByLabel("Name", { exact: true }).fill("Test User");
  await page.getByLabel("Work email").fill("test@example.com");
  await page.getByLabel("What are you working through?").fill("Please help review the evidence coverage.");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByText("Message sent.", { exact: false })).toBeVisible();
  expect(message).toContain(run);
  await page.goto("/contact?context=evidence-review&run=" + run);
  await page.getByRole("button", { name: "Remove reference" }).click();
  await expect(page.getByText(run)).toHaveCount(0);
});

test("product feedback uses its own contact topic", async ({ page }) => {
  await page.goto("/contact?context=feedback&run=12345678-1234-1234-1234-123456789abc");
  await expect(page.getByLabel("How can we help?")).toHaveValue("Product feedback");
  await expect(page.getByRole("button", { name: "Remove reference" })).toBeVisible();
});

test("sandbox findings, lineage, export and signature verify", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Find hidden storage. Prove what was deleted." })).toBeVisible();
  await page.locator(".closing-cta").getByRole("link", { name: "Run the sandbox" }).click();
  await expect(page.getByText("Retained / Leaked", { exact: true })).toBeVisible();
  await expect(page.getByText("96 GB", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Prioritize review" }).click();
  await expect(page.getByRole("button", { name: "Show original order" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Priced candidates first", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Show original order" }).click();
  await page.getByRole("button", { name: /\.parquet/ }).first().click();
  await expect(page.getByLabel("Finding details")).toContainText("Version ID");
  await expect(page.getByLabel("Finding details")).toContainText("Recovery estimate");
  await page.getByRole("button", { name: "Close details" }).click();
  await expect(page.getByLabel("Finding details")).toHaveCount(0);
  await page.getByRole("button", { name: "Lineage", exact: true }).click();
  await expect(page.getByText("demo.warehouse.events / 2").first()).toBeVisible();
  await page.getByRole("button", { name: /part-00000.parquet/ }).click();
  await expect(page.getByLabel("Selected object lineage")).toContainText("part-00000.parquet");
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "JSON", exact: true }).click()]);
  const [html] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "HTML", exact: true }).click()]);
  const [pdf] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "PDF", exact: true }).click()]);
  const [queue] = await Promise.all([page.waitForEvent("download"),
    page.getByRole("link", { name: "Download prioritized review queue" }).click()]);
  const queueCsv = (await readFile((await queue.path())!)).toString();
  expect(queueCsv).toContain("report_fingerprint,captured_at,review_priority");
  expect(queueCsv).toContain("Priced candidate");
  expect((await readFile((await download.path())!)).toString()).toContain('"signature"');
  expect((await readFile((await html.path())!)).toString()).toContain("workpaper");
  expect((await readFile((await pdf.path())!)).subarray(0, 4).toString()).toBe("%PDF");
  await page.goto("/verify");
  await page.getByLabel("JSON file").setInputFiles((await download.path())!);
  await page.getByRole("button", { name: "Verify evidence" }).click();
  await expect(page.getByRole("heading", { name: "Signature valid" })).toBeVisible();
});

test("public verifier distinguishes signed report integrity from unsigned review history", async ({ page }) => {
  await page.route("**/api/verify", route => route.fulfill({ json: {
    valid: true, trustedIssuer: false, reviewPacket: true, reportSignatureValid: true,
    reviewPacketConsistent: true, reviewHistoryAuthenticated: false, reviewCaseStatus: "approved",
    reviewEventCount: 2, reviewHistoryNotice: "Review decisions and notes are not cryptographically signed.",
    fingerprint: "a".repeat(64), issuedAt: "2026-12-15T12:00:00+00:00",
  } }));
  await page.goto("/verify");
  await page.getByLabel("JSON file").setInputFiles({
    name: "review-packet.json", mimeType: "application/json", buffer: Buffer.from("{}"),
  });
  await page.getByRole("button", { name: "Verify evidence" }).click();
  await expect(page.getByRole("heading", { name: "Report signature valid · review links match" })).toBeVisible();
  await expect(page.getByText(/2 linked events/)).toBeVisible();
  await expect(page.getByText(/not cryptographically signed/)).toBeVisible();
});

test("public legal pages are linked and optional analytics respects consent", async ({ page }) => {
  const measurementId = process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID;
  await page.goto("/");
  await page.goto("/docs");
  await expect(page.getByLabel("Documentation version")).toHaveValue("current");
  await expect(page.getByLabel("Documentation version").locator("option")).toHaveText("2.0 (current)");
  await expect(page.getByRole("heading", { name: "Frequently asked questions" })).toBeVisible();
  await expect(page.getByRole("img", { name: /Bergscope architecture/ })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Documentation chapters" }).getByText("Connect sources")).toBeVisible();
  await expect(page.locator('.docs-nav-groups a[href="#preflight"]')).toHaveAttribute("href", "#preflight");
  await expect(page.getByRole("heading", { name: "Check a connection before scanning" })).toBeVisible();
  await expect(page.getByText(/scope, scan settings, and coverage match/)).toBeVisible();
  await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "instant" }));
  await page.getByRole("navigation", { name: "Main navigation" }).getByRole("link", { name: "Home" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
  const companyNavigation = page.getByRole("navigation", { name: "Company" });
  for (const label of ["Privacy", "Cookies & analytics", "Terms", "Refunds & cancellation", "Grievance redressal"]) {
    await expect(companyNavigation.getByRole("link", { name: label, exact: true })).toBeVisible();
  }
  await page.goto("/");
  await expect(page.locator('script[src*="googletagmanager.com/gtag/js"]')).toHaveCount(0);
  if (!measurementId) return;
  await expect(page.getByRole("complementary", { name: "Privacy and analytics settings" })).toBeVisible();
  await page.route("https://www.googletagmanager.com/gtag/js**", route => route.fulfill({
    status: 200,
    contentType: "application/javascript",
    body: "",
  }));
  await page.getByRole("button", { name: "Reject optional" }).click();
  await expect(page.locator('script[src*="googletagmanager.com/gtag/js"]')).toHaveCount(0);
  await page.getByRole("button", { name: "Privacy settings" }).click();
  await page.getByRole("button", { name: "Allow analytics" }).click();
  await expect(page.locator('script[src*="googletagmanager.com/gtag/js"]')).toHaveCount(1);
  await page.getByRole("button", { name: "Privacy settings" }).click();
  await expect(page.getByRole("complementary", { name: "Privacy and analytics settings" })).toBeVisible();
  await page.getByRole("button", { name: "Reject optional" }).click();
  await expect(page.locator('script[src*="googletagmanager.com/gtag/js"]')).toHaveCount(0);
  await expect.poll(() => page.evaluate((id) => (window as unknown as Record<string, unknown>)[`ga-disable-${id}`], measurementId)).toBe(true);
  for (const route of ["/privacy", "/terms", "/refund-policy", "/cookies", "/grievance"]) {
    const response = await page.goto(route);
    expect(response?.ok()).toBeTruthy();
    await expect(page.locator("h1")).toBeVisible();
  }
  await page.goto("/terms");
  await expect(page.getByText(/Lakhyajit Changmai|Chiring Chapori|Dibrugarh|86388\s*10072/i)).toHaveCount(0);
  await expect(page.locator('a[href^="tel:"]')).toHaveCount(0);
});

test("product page presents the Enterprise-style product overview", async ({ page }) => {
  await page.goto("/product");
  await expect(page.getByText("BERGSCOPE INSPECTOR 2.0")).toBeVisible();
  await expect(page.getByRole("heading", { name: "The evidence layer for Iceberg storage you run in production today." })).toBeVisible();
  await expect(page.getByText(/Reconcile Iceberg’s declared file references/)).toBeVisible();
});

test("pricing preserves the selected tier through workspace creation", async ({ page }) => {
  await page.route("**/api/auth/me", route => route.fulfill({ status: 401, contentType: "application/json", body: "{}" }));
  await page.route("**/api/auth/providers", route => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ github: false }) }));
  await page.goto("/pricing");
  await expect(page.getByRole("heading", { name: "Evidence reviews that fit your lakehouse." })).toBeVisible();
  await expect(page.getByText("BERGSCOPE PLANS", { exact: true })).toBeVisible();
  for (const [plan, limits] of [
    ["Design Partner", ["10 evidence runs per month", "25 Iceberg tables per capture", "2 scheduled monitors", "One agreed S3 bucket prefix"]],
    ["Platform", ["30 evidence runs per month", "100 Iceberg tables per capture", "10 scheduled monitors", "Multiple configured prefixes"]],
    ["Enterprise", ["150 evidence runs per month", "500 Iceberg tables per capture", "50 scheduled monitors", "Multiple configured prefixes"]],
  ] as const) {
    const card = page.locator(".pricing-grid article").filter({ has: page.getByRole("heading", { name: plan, exact: true }) });
    for (const limit of limits) await expect(card.getByText(limit, { exact: true })).toBeVisible();
    if (plan === "Enterprise") {
      const colors = await card.evaluate(element => ({
        background: getComputedStyle(element).backgroundImage,
        heading: getComputedStyle(element.querySelector("h2")!).color,
        summary: getComputedStyle(element.querySelector(".pricing-summary")!).color,
      }));
      expect(colors.background).toContain("linear-gradient");
      expect(colors.heading).toBe("rgb(255, 255, 255)");
      expect(colors.summary).toBe("rgb(219, 229, 247)");
    }
  }

  for (const option of [
    { link: "Join the design-partner pilot", plan: "Design Partner" },
    { link: "Choose Platform", plan: "Platform" },
    { link: "Explore Enterprise", plan: "Enterprise" },
  ]) {
    await page.getByRole("link", { name: new RegExp(option.link) }).click();
    await expect(page).toHaveURL(/\/workspace\/signup\?plan=/);
    await expect(page.getByText(new RegExp(`Selected plan: ${option.plan}`))).toBeVisible();
    expect(await page.locator('input[name="legal_acceptance"]').evaluate((input: HTMLInputElement) => input.required && input.validity.valueMissing)).toBeTruthy();
    await page.goto("/pricing");
  }
});

test("contact form sends a scoped support request and confirms success", async ({ page }) => {
  let submitted: Record<string, unknown> | undefined;
  await page.addInitScript(() => {
    localStorage.setItem("bergscope.analytics-consent.v1", "accepted");
    const analyticsWindow = window as Window & { __bergscopeAnalyticsCalls?: unknown[][]; gtag?: (...args: unknown[]) => void };
    analyticsWindow.__bergscopeAnalyticsCalls = [];
    analyticsWindow.gtag = (...args) => analyticsWindow.__bergscopeAnalyticsCalls?.push(args);
  });
  await page.route("https://www.googletagmanager.com/gtag/js**", route => route.fulfill({
    status: 200, contentType: "application/javascript", body: "",
  }));
  await page.route("**/api/contact", async route => {
    submitted = route.request().postDataJSON() as Record<string, unknown>;
    await route.fulfill({ status: 202, contentType: "application/json", body: JSON.stringify({ accepted: true }) });
  });
  await page.goto("/contact");
  await page.getByLabel("How can we help?").selectOption({ label: "Iceberg storage review" });
  await page.getByLabel("Name", { exact: true }).fill("Taylor Engineer");
  await page.getByLabel("Work email").fill("taylor@example.com");
  await page.getByLabel("Company (optional)").fill("Example Data");
  await page.getByLabel("What are you working through?").fill("We need to review noncurrent versions under a specific Iceberg prefix.");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByRole("status")).toContainText("Message sent");
  expect(submitted).toMatchObject({ topic: "Iceberg storage review", email: "taylor@example.com", website: "" });
  const lead = await page.evaluate(() => (window as Window & { __bergscopeAnalyticsCalls?: unknown[][] })
    .__bergscopeAnalyticsCalls?.find(entry => entry[0] === "event" && entry[1] === "generate_lead"));
  expect(lead?.[2]).toEqual({ topic: "Iceberg storage review" });
  expect(JSON.stringify(lead)).not.toContain("taylor@example.com");
});

test("consented GA4 bootstrap preserves Google Tag command arguments", async ({ page }) => {
  const measurementId = process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID;
  test.skip(!measurementId, "Configure the public GA4 measurement ID to exercise the tag bootstrap.");
  await page.addInitScript(() => localStorage.setItem("bergscope.analytics-consent.v1", "accepted"));
  // Keep this test from sending artificial page views to the production property.
  await page.route("https://www.googletagmanager.com/gtag/js**", route => route.fulfill({
    status: 200,
    contentType: "application/javascript",
    body: "",
  }));
  await page.goto("/");
  const tag = page.locator('script#bergscope-gtag');
  await expect(tag).toHaveAttribute("src", new RegExp(encodeURIComponent(measurementId!)));
  const commands = await page.evaluate(() => {
    const layer = (window as Window & { dataLayer?: unknown[] }).dataLayer ?? [];
    return layer
      .filter(entry => Object.prototype.toString.call(entry) === "[object Arguments]")
      .map(entry => Array.from(entry as unknown as ArrayLike<unknown>, value => value instanceof Date ? "Date" : String(value)));
  });
  expect(commands[0]?.[0]).toBe("js");
  expect(commands[1]?.[0]).toBe("config");
  expect(commands[1]?.[1]).toBe(measurementId);
});

test("consented navigation records clean page paths once", async ({ page }) => {
  test.skip(!process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID, "GA4 measurement ID is required.");
  await page.addInitScript(() => localStorage.setItem("bergscope.analytics-consent.v1", "accepted"));
  await page.route("https://www.googletagmanager.com/gtag/js**", route => route.fulfill({
    status: 200, contentType: "application/javascript", body: "",
  }));
  await page.goto("/calculator?private=value#token");
  await expect.poll(async () => page.evaluate(() => {
    const layer = (window as Window & { dataLayer?: ArrayLike<unknown>[] }).dataLayer ?? [];
    return Array.from(layer).filter(entry => entry[0] === "event" && entry[1] === "page_view")
      .map(entry => entry[2]);
  })).toEqual([{ page_path: "/calculator", page_location: expect.stringMatching(/\/calculator$/), page_referrer: "" }]);
  await page.getByRole("link", { name: "Documentation", exact: true }).first().click();
  await expect.poll(async () => page.evaluate(() => {
    const layer = (window as Window & { dataLayer?: ArrayLike<unknown>[] }).dataLayer ?? [];
    return Array.from(layer).filter(entry => entry[0] === "event" && entry[1] === "page_view")
      .map(entry => (entry[2] as { page_path: string }).page_path);
  })).toEqual(["/calculator", "/docs"]);
});

test("consented analytics records aggregate sandbox events without report identifiers", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("bergscope.analytics-consent.v1", "accepted");
    const analyticsWindow = window as Window & { __bergscopeAnalyticsCalls?: unknown[][]; gtag?: (...args: unknown[]) => void };
    analyticsWindow.__bergscopeAnalyticsCalls = [];
    analyticsWindow.gtag = (...args) => analyticsWindow.__bergscopeAnalyticsCalls?.push(args);
  });
  await page.route("https://www.googletagmanager.com/gtag/js**", route => route.fulfill({
    status: 200, contentType: "application/javascript", body: "",
  }));
  await page.route("**/api/demo/polaris", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({
      fingerprint: "a".repeat(64), signature: "test-signature", publicKey: "test-key", issuedAt: "2026-12-12T00:00:00Z",
      payload: { source: "demo", scope: { bucket: "synthetic", prefix: "demo/" }, selector: "synthetic",
        verdict: "Retained / Leaked", coverageIssues: [],
        findings: [{ path: "demo/object.parquet", version: "v1", bytes: 1024, latest: false,
          category: "orphan", eligibleEstimate: true, monthlyUsd: "0.01" }], proof: [], lineage: [],
        summary: { wastedBytes: 1024, wastedGb: "0.00", monthlyUsd: "0.01", findings: 1, reachable: 0,
          objects: 1, versions: 1, proofTargets: 0, unpricedBytes: 0 } },
    }),
  }));
  await page.goto("/");
  await page.locator("#sandbox").getByRole("button", { name: "Run scan" }).click();
  await expect(page.getByText("Retained / Leaked", { exact: true })).toBeVisible();
  const events = await page.evaluate(() => {
    return (window as Window & { __bergscopeAnalyticsCalls?: unknown[][] }).__bergscopeAnalyticsCalls ?? [];
  });
  const scan = events.find(entry => entry[0] === "event" && entry[1] === "sandbox_scan_completed");
  expect(scan).toBeDefined();
  expect(scan?.[2]).toMatchObject({ scenario: "polaris", findings_count: 1 });
  expect(JSON.stringify(scan)).not.toContain("fingerprint");
  expect(JSON.stringify(scan)).not.toContain("demo/object.parquet");
});

test("workspace invitations enforce recipient, role and revocation", async ({ playwright, baseURL }) => {
  const owner = await playwright.request.newContext({ baseURL, extraHTTPHeaders: { Origin: baseURL! } });
  const member = await playwright.request.newContext({ baseURL, extraHTTPHeaders: { Origin: baseURL! } });
  const stranger = await playwright.request.newContext({ baseURL, extraHTTPHeaders: { Origin: baseURL! } });
  const seed = Date.now();
  const memberAddress = "member-" + seed + "@example.test";
  try {
    const user = async (context: typeof owner, email: string) => context.post("/api/auth/signup", {
      data: { email, password: "local-regression-test-passphrase", workspace: "RBAC test", legal_acceptance: true },
    });
    const signedUp = await user(owner, "owner-" + seed + "@example.test");
    expect(signedUp.status()).toBe(201);
    const root = "/api/workspaces/" + (await signedUp.json()).workspace;
    expect((await user(member, memberAddress)).status()).toBe(201);
    expect((await user(stranger, "stranger-" + seed + "@example.test")).status()).toBe(201);
    expect((await member.get(root + "/scans")).status()).toBe(403);
    const invited = await owner.post(root + "/members", { data: { email: memberAddress, role: "member" } });
    expect(invited.ok()).toBeTruthy();
    const token = (await invited.json()).invitation;
    expect((await stranger.post("/api/invitations/accept", { data: { token } })).status()).toBe(404);
    expect((await member.post("/api/invitations/accept", { data: { token } })).ok()).toBeTruthy();
    expect((await member.post("/api/invitations/accept", { data: { token } })).status()).toBe(404);
    expect((await member.get(root + "/scans")).ok()).toBeTruthy();
    expect((await member.post(root + "/keys", { data: { name: "Forbidden" } })).status()).toBe(403);
    const roster = await (await owner.get(root + "/members")).json() as { id: string; email: string }[];
    const enrolled = roster.find(entry => entry.email === memberAddress)!;
    expect((await owner.delete(root + "/members/" + enrolled.id)).ok()).toBeTruthy();
    expect((await member.get(root + "/scans")).status()).toBe(403);
  } finally {
    await Promise.all([owner.dispose(), member.dispose(), stranger.dispose()]);
  }
});

test("API keys enforce scopes, count authorized requests and revoke cleanly", async ({ playwright, baseURL }) => {
  const owner = await playwright.request.newContext({ baseURL, extraHTTPHeaders: { Origin: baseURL! } });
  const seed = Date.now();
  try {
    const signedUp = await owner.post("/api/auth/signup", {
      data: {
        email: `api-key-owner-${seed}@example.test`,
        password: "local-regression-test-passphrase",
        workspace: "API key regression",
        legal_acceptance: true,
      },
    });
    expect(signedUp.status()).toBe(201);
    const workspace = (await signedUp.json()).workspace as string;
    const root = `/api/workspaces/${workspace}`;
    const created = await owner.post(`${root}/keys`, { data: { name: "Read-only integration", scopes: ["scans:read"] } });
    expect(created.status()).toBe(201);
    const key = (await created.json()).token as string;
    const integration = await playwright.request.newContext({
      baseURL,
      extraHTTPHeaders: { Authorization: `Bearer ${key}` },
    });
    try {
      expect((await integration.get(`${root}/scans`)).status()).toBe(200);
      expect((await integration.get(`${root}/monitors`)).status()).toBe(403);
      const listed = await (await owner.get(`${root}/keys`)).json() as { id: string; request_count: number }[];
      expect(listed[0].request_count).toBe(1);
      expect((await owner.delete(`${root}/keys/${listed[0].id}`)).ok()).toBeTruthy();
      expect((await integration.get(`${root}/scans`)).status()).toBe(403);
    } finally {
      await integration.dispose();
    }
  } finally {
    await owner.dispose();
  }
});

test("public hero links return signed-in users to their workspace", async ({ page }) => {
  await page.route("**/api/auth/me", route => route.fulfill({
    status: 200, contentType: "application/json",
    body: JSON.stringify({ email: "member@example.test", workspaces: [{ id: "test", name: "Team", role: "owner" }] }),
  }));
  for (const path of ["/", "/product"]) {
    await page.goto(path);
    await expect(page.getByRole("link", { name: "Enter the workspace" })).toHaveAttribute("href", "/workspace");
  }
});

test("public hero links offer signup without a session", async ({ page }) => {
  await page.route("**/api/auth/me", route => route.fulfill({ status: 401, body: "{}" }));
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Create a workspace" })).toHaveAttribute("href", "/workspace/signup");
});

test("workspace service failure shows a retry state instead of sign-in", async ({ page }) => {
  let sessionChecks = 0;
  await page.route("**/api/auth/me", route => {
    sessionChecks += 1;
    return sessionChecks === 1
      ? route.fulfill({ status: 503, json: { status: "degraded" } })
      : route.fulfill({ status: 401, json: { detail: "Authentication required." } });
  });
  await page.route("**/api/auth/providers", route => route.fulfill({ json: { github: false } }));

  await page.goto("/workspace");
  await expect(page.getByRole("heading", { name: "Workspace temporarily unavailable" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Sign in" })).toHaveCount(0);
  await page.getByRole("button", { name: "Retry connection" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(sessionChecks).toBe(2);
});

test("public pages explain when workspace actions are unavailable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  let degraded = true;
  let healthChecks = 0;
  await page.route("**/api/health", route => route.fulfill({
    headers: { "cache-control": "no-store" },
    status: degraded ? 503 : 200,
    json: degraded ? { status: "degraded" } : { status: "ready" },
  }).then(() => { healthChecks += 1; }));

  await page.goto("/");
  const notice = page.getByRole("status").filter({ hasText: "Workspace actions are temporarily unavailable." });
  await expect(notice).toBeVisible();
  await expect(notice).toContainText("Public docs and sample reports remain available.");
  const noticeFits = await notice.evaluate(element => element.getBoundingClientRect().right <= window.innerWidth);
  expect(noticeFits).toBe(true);

  await page.waitForTimeout(100);
  const checksBeforeRecovery = healthChecks;
  degraded = false;
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(page.getByText("Workspace actions are temporarily unavailable.")).toHaveCount(0);
  expect(healthChecks).toBe(checksBeforeRecovery + 1);

  const checksAfterRecovery = healthChecks;
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await page.waitForTimeout(200);
  expect(healthChecks).toBe(checksAfterRecovery + 1);
});

test("versioning and clean cases run and the mobile calculator works", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: /Versioning trap/ }).click();
  await page.getByRole("button", { name: "Run scan" }).click();
  await expect(page.getByText("Noncurrent", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /Clean deletion/ }).click();
  await page.getByRole("button", { name: "Run scan" }).click();
  await expect(page.getByText("Verified Purged", { exact: true })).toBeVisible();
  await page.goto("/calculator");
  await expect(page.locator(".calculator-result > strong")).toHaveText("$27.37 / month");
  const widths = await page.evaluate(() => ({ screen: window.innerWidth, document: document.documentElement.scrollWidth }));
  expect(widths.document).toBeLessThanOrEqual(widths.screen);
});

test("mobile documentation navigation and architecture diagram fit without horizontal scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/docs");
  const dimensions = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth }));
  expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport);
  await page.getByText("Browse documentation", { exact: true }).click();
  await expect(page.getByRole("navigation", { name: "Documentation contents" }).getByRole("link", { name: "Amazon S3 and AWS Glue" })).toBeVisible();
  await page.getByRole("link", { name: "Architecture and concepts", exact: true }).click();
  await expect(page.getByRole("img", { name: /Bergscope architecture/ })).toBeVisible();
  const afterNavigation = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth }));
  expect(afterNavigation.document).toBeLessThanOrEqual(afterNavigation.viewport);
});

test("workspace offline scan queues, streams and publishes a receipt", async ({ page, request, baseURL }) => {
  await page.addInitScript(() => {
    localStorage.setItem("bergscope.analytics-consent.v1", "accepted");
    const analyticsWindow = window as Window & { __bergscopeAnalyticsCalls?: unknown[][]; gtag?: (...args: unknown[]) => void };
    analyticsWindow.__bergscopeAnalyticsCalls = [];
    analyticsWindow.gtag = (...args) => analyticsWindow.__bergscopeAnalyticsCalls?.push(args);
  });
  await page.goto("/workspace");
  await page.getByRole("button", { name: "Create a workspace" }).click();
  await page.getByLabel("Workspace name").fill("Browser regression");
  await page.getByLabel("Email").fill("test-" + Date.now() + "@example.test");
  await page.getByLabel("Password", { exact: true }).fill("test-password-42-in-local");
  await page.getByLabel(/I agree to the/).check();
  await page.getByRole("button", { name: "Create workspace", exact: true }).click();
  if (await page.getByRole("button", {name:"Navigation", exact:true}).isVisible()) await page.getByRole("button", {name:"Navigation", exact:true}).click();
  await expect(page.getByRole("button", {name:/Browser regression/})).toBeVisible();
  await expect(page.getByRole("heading", { name: "Evidence summary" })).toBeVisible();
  await page.getByRole("button", { name: "Evidence runs", exact: true }).click();
  await expect(page).toHaveURL(/#page=runs$/);
  await page.getByRole("button", { name: "Reports", exact: true }).click();
  await expect(page).toHaveURL(/#page=reports$/);
  await page.goBack();
  await expect(page).toHaveURL(/#page=runs$/);
  await expect(page.getByRole("heading", { name: "Upload an offline bundle" })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Upload an offline bundle" })).toBeVisible();
  await page.getByRole("button", { name: "Overview", exact: true }).click();
  await expect(page.getByText("Complete an evidence run to populate the storage map.")).toBeVisible();
  await page.getByRole("button", { name: "Upload bundle" }).click();
  await expect(page.getByLabel("Metadata ZIP")).toBeFocused();
  const file = await request.get("/api/demo/clean/bundle");
  expect(file.ok()).toBeTruthy();
  await page.getByLabel("Other storage-class rates (optional JSON)").fill('{"STANDARD_IA":"0.0125"}');
  await page.getByLabel("Metadata ZIP").setInputFiles({ name: "clean.zip", mimeType: "application/zip", buffer: await file.body() });
  await page.getByRole("button", { name: "Queue analysis" }).click();
  await expect(page.getByText("Verified Purged", { exact: true })).toBeVisible({ timeout: 30_000 });
  await expect.poll(() => page.evaluate(() => {
    const calls = (window as Window & { __bergscopeAnalyticsCalls?: unknown[][] }).__bergscopeAnalyticsCalls ?? [];
    return calls.filter(call => call[0] === "event").map(call => [call[1], call[2]]);
  })).toEqual(expect.arrayContaining([["evidence_run_accepted", {
    capture_method: "offline_bundle", synthetic_sample: true,
  }]]));
  expect(await page.evaluate(() => {
    const calls = (window as Window & { __bergscopeAnalyticsCalls?: unknown[][] }).__bergscopeAnalyticsCalls ?? [];
    return calls.some(call => call[0] === "event" && call[1] === "workspace_report_completed");
  })).toBe(false);
  await page.getByRole("button", { name: "Publish fingerprint receipt" }).click();
  await expect(page.getByText("Fingerprint receipt published.")).toBeVisible();
  const fingerprint = await page.locator(".fingerprint code").textContent();
  const ownWorkspace = await page.context().request.get("/api/auth/me").then(response => response.json()).then(person => person.workspaces[0].id as string);
  async function navigate(name: string) {
    const menu = page.getByRole("button", {name:"Navigation", exact:true});
    if (await menu.isVisible() && await menu.getAttribute("aria-expanded") === "false") await menu.click();
    await page.getByRole("button", {name, exact:true}).click();
  }
  await navigate("API keys");
  await page.getByLabel("Key label").fill("Browser isolation key");
  await page.getByRole("button", { name: "Create key" }).click();
  const key = await page.locator("code.wrap").filter({ hasText: "il_" }).last().textContent();
  expect(key).toMatch(/^il_/);
  const other = await request.post("/api/auth/signup", { headers: { Origin: baseURL! }, data: {
    email: "isolated-" + Date.now() + "@example.test", password: "local-test-password-phrase", workspace: "Isolated workspace", legal_acceptance: true } });
  expect(other.status()).toBe(201);
  const otherWorkspace = (await other.json()).workspace as string;
  const authorization = { Authorization: "Bearer " + key };
  const ownRuns = await (await request.get("/api/workspaces/" + ownWorkspace + "/scans", { headers: authorization })).json();
  expect(ownRuns.length).toBeGreaterThan(0);
  expect((await request.get("/api/workspaces/" + ownWorkspace + "/scans/" + ownRuns[0].id,
    { headers: authorization })).status()).toBe(200);
  expect((await request.get("/api/workspaces/" + otherWorkspace + "/scans", { headers: authorization })).status()).toBe(403);
  expect((await request.get("/api/workspaces/" + otherWorkspace + "/scans/" + ownRuns[0].id,
    { headers: authorization })).status()).toBe(403);
  expect((await page.context().request.get("/api/workspaces/" + otherWorkspace + "/keys")).status()).toBe(403);
  await navigate("Billing");
  await expect(page.getByText(/Online checkout is temporarily unavailable while billing activation is being finalized\./)).toBeVisible();
  const disabledCheckout = await page.context().request.post("/api/workspaces/" + ownWorkspace + "/billing/checkout", {
    headers: { Origin: baseURL! }, data: { provider: "stripe", plan: "platform" },
  });
  expect(disabledCheckout.status()).toBe(503);
  await navigate("Evidence runs");
  page.once("dialog", dialog => dialog.accept());
  await page.getByRole("button", { name: /Delete offline run/ }).click();
  await expect(page.getByText(/Evidence run and source bundle deleted/)).toBeVisible();
  await page.goto("/verify");
  await page.getByLabel("SHA-256 fingerprint").fill(fingerprint!);
  await page.getByRole("button", { name: "Look up receipt" }).click();
  await expect(page.getByRole("heading", { name: "Receipt found" })).toBeVisible();
});
