import { createRequire } from "node:module";
import { writeFile } from "node:fs/promises";
import assert from "node:assert/strict";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "chromium", headless: true });
try {
  const page = await browser.newPage();
  await page.goto(process.env.BASE_URL || "http://127.0.0.1:5173");
  await page.getByRole("button", { name: "A lesson learned" }).waitFor();
  await page.evaluate(() => { window.postwaveReloadProof = "same-document"; });
  await writeFile("test-results/hmr-ready", "ready");
  await page.waitForFunction(() => getComputedStyle(document.documentElement)
    .getPropertyValue("--postwave-docker-hmr").trim() === "verified", undefined, { timeout: 45000 });
  assert.equal(await page.evaluate(() => window.postwaveReloadProof), "same-document");
  console.log("PASS Windows-host CSS edit updated the open browser without document reload.");
} finally {
  await browser.close();
}
