import { createRequire } from "node:module";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const candidate = (id, provider, score) => ({
  id, provider, model: provider + "-test", post: provider + " draft: a practical lesson for small teams.",
  review: { candidate_id: id, scores: { grounding: score, audience_fit: score, hook: score, readability: score, actionability: score },
    rationale: "A specific, grounded draft for this audience.", improvements: ["Add a concrete example from your own work."], concerns: ["Verify any personal claims before posting."] },
  overall_score: score,
});
const result = () => {
  const candidates = [candidate("draft-a", "gemini", 7), candidate("draft-b", "groq", 9)];
  return { post: candidates[1].post, selected_candidate_id: "draft-b", recommended_candidate_id: "draft-b",
    candidates, judge_status: "reviewed", judge_model: "gemini-judge-test", warnings: [] };
};
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || "msedge", headless: true });
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, permissions: ["clipboard-read", "clipboard-write"] });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  let mode = "success";
  await page.route("**/api/generate-post", async route => {
    const thisMode = mode;
    if (thisMode === "delay") await new Promise(resolve => setTimeout(resolve, 600));
    const data = result();
    if (thisMode === "unavailable") {
      data.judge_status = "unavailable"; data.recommended_candidate_id = null;
      data.selected_candidate_id = "draft-a"; data.post = data.candidates[0].post;
      data.candidates.forEach(c => { c.review = null; c.overall_score = null; });
      data.warnings = ["Judge review is unavailable. This draft is unranked."];
    }
    if (thisMode === "partial") {
      data.candidates = [data.candidates[0]];
      data.post = data.candidates[0].post;
      data.recommended_candidate_id = data.selected_candidate_id = "draft-a";
      data.warnings = ["Groq could not return a draft. Comparison is incomplete.", "Only one draft is available."];
    }
    await route.fulfill({status: thisMode === "error" ? 502 : 200, contentType: "application/json",
      body: JSON.stringify(thisMode === "error" ? {detail: "Please try again."} : data)}).catch(() => {});
  });
  await page.route("**/api/review-post", async route => {
    const input = route.request().postDataJSON();
    const c = candidate("edited-draft", "user", 8);
    c.post = input.post;
    await route.fulfill({contentType: "application/json", body: JSON.stringify({
      post: c.post, selected_candidate_id: c.id, recommended_candidate_id: c.id, candidates: [c],
      judge_status: "reviewed", judge_model: "gemini-judge-test", warnings: [],
    })});
  });
  await page.goto(new URL("/studio", process.env.BASE_URL || "http://127.0.0.1:5188").href);
  await page.getByRole("button", {name: "A lesson learned"}).click();
  await page.getByRole("button", {name: "Generate & compare"}).click();
  await page.getByText("Editorial score: 9.00 / 10", {exact:true}).waitFor();
  assert.match(await page.locator("#draft").inputValue(), /^groq draft/);
  assert.equal(await page.getByText("Judge's pick", {exact:true}).count(), 1);
  await page.locator(".candidate-card").first().getByRole("button", {name: "Use this draft"}).click();
  assert.match(await page.locator("#draft").inputValue(), /^gemini draft/);
  await page.getByText("Editorial score: 7.00 / 10", {exact:true}).waitFor();
  await page.locator("#draft").fill("My edited draft with a concrete example.");
  const restore = page.locator(".candidate-card").first().getByRole("button", {name:"Use this draft"});
  for (const accept of [false, true]) {
    page.once("dialog", dialog => accept ? dialog.accept() : dialog.dismiss());
    await restore.click();
    if (accept) assert.match(await page.locator("#draft").inputValue(), /^gemini draft/);
    else assert.equal(await page.locator("#draft").inputValue(), "My edited draft with a concrete example.");
  }
  await page.locator("#draft").fill("My edited draft with a concrete example.");
  assert.equal(await page.locator(".review-details").count(), 0);
  await page.getByText(/Previous scores and suggestions do not apply/).waitFor();
  await page.getByRole("button", {name: "Review current draft"}).click();
  await page.getByText("Editorial score: 8.00 / 10", {exact:true}).waitFor();
  await page.getByRole("button", {name: "Copy text"}).click();
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), "My edited draft with a concrete example.");
  await page.locator("#audience").fill("Product designers");
  assert.equal(await page.locator(".review-details").count(), 0);
  await page.getByRole("button", {name: "Compare new drafts"}).click();
  await page.getByText("Editorial score: 9.00 / 10", {exact:true}).waitFor();
  await mkdir("test-results", {recursive:true});
  await page.screenshot({path:"test-results/judge-desktop.png", fullPage:true});
  mode = "error";
  await page.getByRole("button", {name: "Compare new drafts"}).click();
  await page.getByRole("alert").waitFor();
  assert.match(await page.locator("#draft").inputValue(), /^groq draft/);
  mode = "unavailable";
  await page.getByRole("button", {name: "Compare new drafts"}).click();
  await page.getByText("Judge review is unavailable. This draft is unranked.", {exact:true}).waitFor();
  assert.equal(await page.getByText("Judge's pick", {exact:true}).count(), 0);
  assert.equal(await page.locator(".review-details").count(), 0);
  mode = "partial";
  await page.getByRole("button", {name: "Compare new drafts"}).click();
  await page.getByText("Only available draft", {exact:true}).waitFor();
  assert.equal(await page.getByText("Judge's pick", {exact:true}).count(), 0);
  mode = "delay";
  await page.getByRole("button", {name: "Compare new drafts"}).click();
  await page.getByRole("button", {name: "Start fresh"}).click();
  await page.waitForTimeout(800);
  assert.equal(await page.locator("#draft").count(), 0);
  assert.equal(await page.locator(".candidate-card").count(), 0);
  mode = "success";
  await page.setViewportSize({width:360, height:800});
  await page.getByRole("button", {name:"A lesson learned"}).click();
  await page.getByRole("button", {name:"Generate & compare"}).click();
  await page.getByText("Editorial score: 9.00 / 10", {exact:true}).waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  await page.screenshot({path:"test-results/judge-mobile.png", fullPage:true});
  assert.deepEqual(errors, []);
  console.log("PASS: recommended draft, alternatives, stale reviews, re-review, clipboard, failures, partial results, reset race, mobile layout; no runtime errors.");
} finally {
  await browser.close();
}
