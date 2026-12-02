import { createRequire } from "node:module";
import { mkdir } from "node:fs/promises";
import assert from "node:assert/strict";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || "playwright");
const browser = await chromium.launch();
const output = "/work/test-results/batch3";
await mkdir(output, { recursive: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  let calls = 0, release;
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  await page.route("**/api/generate-post", async route => {
    calls++;
    await new Promise(resolve => { release = resolve; });
    const candidate = { id: "draft-a", provider: "gemini", model: "mock", post: "A real session fixture about a practical project lesson.", review: null, overall_score: null };
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ post: candidate.post, candidates: [candidate], selected_candidate_id: candidate.id, recommended_candidate_id: null, judge_status: "unavailable", judge_model: "mock", warnings: [] }) });
  });
  await page.goto("http://127.0.0.1:5173/");
  await page.evaluate(() => document.fonts.ready);
  const overview = page.locator(".overview");
  for (const width of [1920, 1440, 1024, 768, 390, 360]) {
    await page.setViewportSize({ width, height: 1000 });
    await page.waitForTimeout(600);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `overflow ${width}`);
    await page.screenshot({ path: `${output}/overview-${width}.png`, fullPage: true });
  }
  await page.setViewportSize({ width: 1440, height: 1000 });
  const brief = page.getByLabel("What’s worth sharing today?");
  const proceed = page.getByRole("button", { name: "Continue in AI Studio", exact: true });
  assert.equal(await proceed.isDisabled(), true);
  await brief.fill("short"); await brief.blur();
  await page.getByText("Add 10 to 5,000 characters about a real experience or idea.").waitFor();
  assert.equal(await brief.evaluate(e => e.getAttribute("aria-describedby").split(" ").every(id => document.getElementById(id))), true);
  await brief.fill("x".repeat(5001));
  assert.equal((await brief.inputValue()).length, 5000);
  await brief.fill("I reduced deployment errors by adding a clear rollback checklist to our project.");
  for (const name of ["Project showcase", "Learning insight", "Technical explanation", "Professional experience", "Industry observation"]) {
    await overview.getByRole("button", { name, exact: true }).click();
    assert.equal(await overview.getByRole("button", { name, exact: true }).getAttribute("aria-pressed"), "true");
  }
  assert.match(await brief.inputValue(), /^I reduced/);
  await page.screenshot({ path: `${output}/composer-entered.png`, fullPage: true });
  await proceed.click();
  assert.equal(new URL(page.url()).pathname, "/studio");
  assert.match(await page.locator("#idea").inputValue(), /^I reduced/);
  assert.equal(calls, 0);
  await page.waitForTimeout(600); // Capture the settled route, after its 500ms entrance.
  await page.screenshot({ path: `${output}/studio-transferred.png`, fullPage: true });
  await page.locator("#draft").fill("Keep this unsaved draft exactly as written.");
  await page.locator(".desktop-sidebar").getByRole("link", { name: "Overview", exact: true }).click();
  await brief.fill("A different brief about explaining database transactions to a new teammate.");
  await proceed.click();
  const confirm = page.getByRole("dialog", { name: "Replace Studio brief?", exact: true });
  await confirm.waitFor();
  await page.keyboard.press("Control+k");
  assert.equal(await page.locator("dialog[open]").count(), 1);
  await page.screenshot({ path: `${output}/replace-confirmation.png` });
  await page.keyboard.press("Escape");
  assert.equal(await proceed.evaluate(e => e === document.activeElement), true);
  assert.match(await page.locator("#idea").inputValue(), /^I reduced/);
  await proceed.click();
  await confirm.getByRole("button", { name: "Replace brief and continue" }).click();
  assert.match(await page.locator("#idea").inputValue(), /^A different brief/);
  assert.equal(await page.locator("#draft").inputValue(), "Keep this unsaved draft exactly as written.");
  assert.equal(calls, 0);
  await page.getByRole("button", { name: "Compare new drafts", exact: true }).click();
  await page.locator(".desktop-sidebar").getByRole("link", { name: "Overview", exact: true }).click();
  assert.equal(await proceed.isDisabled(), true);
  await page.getByText("Studio is working on your draft", { exact: true }).waitFor();
  release();
  await overview.getByText("A real session fixture about a practical project lesson.", { exact: true }).waitFor();
  assert.equal(calls, 1);
  for (const [name, path] of [["AI Studio", "/studio"], ["Brand DNA", "/brand-dna"], ["Knowledge Base", "/knowledge"], ["Content Planner", "/planner"], ["Content Library", "/library"], ["Analytics", "/analytics"]]) {
    await overview.locator(".feature-link").filter({ has: page.getByRole("heading", { name, exact: true }) }).click();
    assert.equal(new URL(page.url()).pathname, path);
    await page.goBack();
  }
  await page.emulateMedia({ reducedMotion: "reduce" });
  assert.equal(await overview.locator(".overview-hero").evaluate(e => getComputedStyle(e).animationName), "none");
  await page.setViewportSize({ width: 360, height: 844 });
  await brief.fill("A safe brief to check the mobile confirmation dialog.");
  await proceed.click();
  await confirm.waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await page.keyboard.press("Escape");
  assert.deepEqual(errors, []);
  console.log("PASS Overview: six viewports, suggestions, validation, no auto generation, safe transfer/cancel, modal focus and overlay isolation, draft retention, busy guard, real session fixture, feature routes, reduced motion, no console errors.");
} finally { await browser.close(); }
