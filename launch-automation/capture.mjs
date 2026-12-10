import { mkdir, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium } from "../apps/web/node_modules/@playwright/test/index.mjs";

const origin = process.env.LEDGER_PREVIEW_ORIGIN ?? "http://localhost:3000";
const output = resolve(process.argv[2] ?? "showcase-output");
await mkdir(output, { recursive: true });
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.goto(origin);
  await page.screenshot({ path: resolve(output, "landing.png"), fullPage: true });
  await page.getByRole("button", { name: "Run scan" }).click();
  await page.getByText("Retained / Leaked", { exact: true }).waitFor();
  await page.locator(".sandbox").screenshot({ path: resolve(output, "findings.png") });
  await page.getByRole("button", { name: "Lineage", exact: true }).click();
  await page.locator(".sandbox").screenshot({ path: resolve(output, "lineage.png") });
  for (const [name, path] of [
    ["social.png", "/og/polaris"],
    ["proof.json", "/api/demo/polaris/export/json"],
    ["workpaper.pdf", "/api/demo/polaris/export/pdf"],
  ]) {
    const response = await page.request.get(origin + path);
    if (!response.ok()) throw new Error("Preview request failed for " + path);
    await writeFile(resolve(output, name), await response.body());
  }
} finally {
  await browser.close();
}
