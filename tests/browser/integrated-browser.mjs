import { createRequire } from "node:module";
import assert from "node:assert/strict";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "msedge", headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.goto(new URL("/studio", process.env.BASE_URL || "http://127.0.0.1:5173").href);
  assert.equal(await page.locator("vite-error-overlay").count(), 0);
  await page.getByRole("button", { name: "A lesson learned" }).click();
  const responsePromise = page.waitForResponse(r => r.url().endsWith("/api/generate-post"));
  await page.getByRole("button", { name: "Generate & compare" }).click();
  const response = await responsePromise;
  assert.equal(response.status(), 200);
  assert.match(response.headers()["x-request-id"], /^[0-9a-f-]{36}$/);
  await page.getByText("Editorial score: 9.00 / 10", { exact: true }).waitFor();
  assert.equal(await page.locator(".candidate-card").count(), 2);
  assert.match(await page.locator("#draft").inputValue(), /^groq draft/);
  await page.locator("#draft").fill("Manually edited example from my project.");
  await page.getByRole("button", { name: "Review current draft" }).click();
  await page.getByText("Editorial score: 8.00 / 10", { exact: true }).waitFor();
  for (const mode of ["partial", "unavailable"]) {
    await page.locator("#idea").fill("A useful " + mode + " lesson from my work.");
    await page.getByRole("button", { name: "Compare new drafts" }).click();
    if (mode === "partial") await page.getByText("Only available draft", { exact: true }).waitFor();
    else await page.getByText(/Judge review is unavailable/).waitFor();
  }
  assert.deepEqual(errors, []);
  console.log("PASS integrated browser -> Vite -> FastAPI -> mocked writers -> real judge validation/ranking, review and failure recovery.");
} finally {
  await browser.close();
}
