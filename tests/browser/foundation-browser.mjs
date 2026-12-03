import { createRequire } from "node:module";
import { mkdir } from "node:fs/promises";
import assert from "node:assert/strict";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "chromium", headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => { if (message.type() === "error" && !message.text().includes("503")) errors.push(message.text()); });
  await page.goto(new URL("/studio", process.env.BASE_URL || "http://127.0.0.1:5173").href);
  await page.evaluate(() => document.fonts.ready);
  assert.equal(await page.title(), "AI Studio · PostWave AI");
  assert.equal(await page.locator("vite-error-overlay").count(), 0);
  assert.equal(await page.evaluate(() => document.fonts.check('16px "Geist"')), true);
  assert.equal(await page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor), "rgb(12, 16, 21)");
  const contrast = await page.evaluate(() => {
    const style = getComputedStyle(document.documentElement);
    const luminance = token => {
      const values = style.getPropertyValue(`--color-${token}`).trim().split(/\s+/).map(Number)
        .map(value => { const s = value / 255; return s <= .04045 ? s / 12.92 : ((s + .055) / 1.055) ** 2.4; });
      return values[0] * .2126 + values[1] * .7152 + values[2] * .0722;
    };
    const ratio = (a, b) => { const x = luminance(a), y = luminance(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
    return { body: ratio("text", "surface"), muted: ratio("muted", "elevated"), primary: ratio("on-accent", "accent"), controls: ratio("control-border", "surface") };
  });
  assert.ok(contrast.body >= 4.5 && contrast.muted >= 4.5 && contrast.primary >= 4.5 && contrast.controls >= 3);
  assert.equal(await page.locator(".judge-panel, .result-column").count(), 0);
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(() => document.activeElement.textContent), "Skip to content");
  await page.keyboard.press("Enter");
  assert.equal(await page.evaluate(() => document.activeElement.id), "main-content");
  await page.locator("#idea").fill("short");
  await page.locator("#audience").focus();
  assert.equal(await page.locator("#audience").evaluate(el => getComputedStyle(el).outlineStyle), "solid");
  assert.equal(await page.locator("#idea").getAttribute("aria-invalid"), "true");
  assert.match(await page.locator("#idea").getAttribute("aria-describedby"), /idea-error/);
  await page.locator("#audience").fill(" ");
  await page.locator("#style").focus();
  assert.equal(await page.locator("#audience").getAttribute("aria-invalid"), "true");
  assert.equal(await page.getByRole("button", { name: "Generate & compare" }).isDisabled(), true);
  await mkdir("test-results/batch1", { recursive: true });
  await page.screenshot({ path: "test-results/batch1/desktop-errors.png", fullPage: true });
  await page.getByRole("button", { name: "Start fresh" }).click();
  await page.screenshot({ path: "test-results/batch1/desktop-empty.png", fullPage: true });
  await page.getByRole("button", { name: "A lesson learned" }).click();
  assert.equal(await page.getByRole("button", { name: "Generate & compare" }).evaluate(el => getComputedStyle(el).backgroundColor), "rgb(184, 214, 248)");
  await page.screenshot({ path: "test-results/batch1/desktop-ready.png", fullPage: true });
  await page.locator("#style").selectOption("Storytelling");
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  await page.route("**/api/generate-post", async route => {
    await gate;
    await route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "Mock service unavailable. Please try again." }) });
  });
  await page.getByRole("button", { name: "Generate & compare" }).click();
  await page.getByRole("status").filter({hasText:"Generating and comparing your drafts..."}).waitFor();
  assert.equal(await page.locator("#idea").isDisabled(), true);
  assert.equal(await page.locator(".judge-panel, .result-column").count(), 0);
  await page.screenshot({ path: "test-results/batch1/desktop-loading.png", fullPage: true });
  release();
  await page.getByRole("alert").waitFor();
  await page.getByRole("button", { name: "Dismiss error" }).click();
  await page.getByRole("button", { name: "Start fresh" }).click();
  await page.emulateMedia({ reducedMotion: "reduce" });
  const transition = await page.getByRole("button", { name: "Start fresh" }).evaluate(el => getComputedStyle(el, "::before").transitionDuration);
  assert.equal(transition, "0s");
  for (const width of [360, 390, 768]) {
    await page.setViewportSize({ width, height: 844 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    const controls = await page.locator("button").evaluateAll(elements => elements.filter(el => el.checkVisibility()).map(el => el.getBoundingClientRect().height));
    assert.ok(controls.every(height => height >= 44));
    await page.screenshot({ path: `test-results/batch1/width-${width}.png`, fullPage: true });
  }
  assert.deepEqual(errors, []);
  console.log("PASS foundation: loaded Geist, palette, empty/loading/error states, labels, validation, keyboard skip link, native select, disabled controls, reduced motion, 44px targets, 360/390/768px overflow, no runtime errors.");
} finally { await browser.close(); }
