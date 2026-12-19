import { createRequire } from "node:module";
import { mkdir } from "node:fs/promises";
import assert from "node:assert/strict";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE);
const browser = await chromium.launch({ channel: "chromium", args: ["--no-sandbox"] });
const folder = "docs/development/day-08-screenshots";
const smoke = process.argv.includes("--smoke");
if (!smoke) await mkdir(folder, { recursive: true });
try {
  for (const theme of (smoke ? ["midnight-steel"] : ["midnight-steel", "warm-obsidian"])) {
    for (const mobile of (smoke ? [false] : [false, true])) {
      const page = await browser.newPage({ viewport: mobile ? { width: 390, height: 844 } : { width: 1440, height: 960 } });
      await page.addInitScript(theme => localStorage.setItem("postwave.theme", theme), theme);
      await page.goto("http://127.0.0.1:5173/studio");
      const control = action => page.request.post("http://127.0.0.1:8000/fixture/" + action);
      await control("hold");
      const idea = page.locator("#idea");
      await idea.fill(mobile ? "Groq finishes first on our checklist." : "We improved our release checklist.");
      const generate = page.getByRole("button", { name: "Generate & compare" });
      await generate.click();
      const progress = page.getByRole("region", { name: "Generation progress" });
      await progress.locator('dd[data-state="completed"]').waitFor();
      assert.equal(await progress.locator('dd[data-state="completed"]').locator("..").locator("dt").textContent(), mobile ? "Groq" : "Gemini");
      await progress.scrollIntoViewIfNeeded();
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      if (!smoke) await page.screenshot({ path: folder + "/" + theme + (mobile ? "-mobile.png" : "-desktop.png") });
      await control("release");
      await page.locator("#draft").waitFor();
      assert.match(await page.locator("#draft").inputValue(), /gemini/);
      if (!mobile && theme === "midnight-steel") {
        await page.locator("#draft").fill("My edited working draft.");
        await page.getByRole("button", { name: /^Refine$/ }).click();
        await page.getByRole("button", { name: "Make it more concise" }).click();
        await page.getByRole("button", { name: "Accept revision" }).click();
        await page.getByRole("button", { name: "Review current draft" }).click();
        await page.getByText("Draft kept. Judge review is unavailable.").waitFor();
        await idea.fill("Our partial recovery checklist.");
        await page.getByRole("button", { name: "Compare new drafts" }).click();
        await page.getByText(/Only one draft is available/).first().waitFor();
        await idea.fill("Testing both unavailable writers.");
        await page.getByRole("button", { name: "Compare new drafts" }).click();
        await page.getByRole("alert").filter({ hasText: "Generation could not finish" }).waitFor();
        const before = await page.locator("#draft").inputValue();
        await control("hold");
        await idea.fill("We improved our editorial checklist.");
        await page.getByRole("button", { name: "Compare new drafts" }).click();
        await progress.locator('dd[data-state="completed"]').waitFor();
        await page.getByRole("button", { name: "Stop waiting" }).click();
        assert.equal(await page.locator("#draft").inputValue(), before);
        await page.getByRole("button", { name: "Start fresh" }).click();
        await control("release");
        // Delay one transport rejection until its replacement owns the UI.
        await page.evaluate(() => {
          const original = window.fetch;
          window.fetch = (...args) => {
            if (args[0] !== "/api/generate-post/stream") return original(...args);
            window.fetch = original;
            return new Promise((_, reject) => { window.rejectOld = () => reject(new Error("stale failure")); });
          };
        });
        await idea.fill("A superseded checklist request.");
        await generate.click();
        await page.getByRole("button", { name: "Start fresh" }).click();
        await control("hold");
        await idea.fill("New brief after cancellation.");
        await generate.click();
        await progress.locator('dd[data-state="completed"]').waitFor();
        await page.evaluate(() => window.rejectOld());
        assert.equal(await page.getByRole("alert").count(), 0);
        assert.ok(await generate.isDisabled());
        await control("release");
        await page.locator("#draft").waitFor();
      }
      await page.close();
    }
  }
} finally { await browser.close(); }
