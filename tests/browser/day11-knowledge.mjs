import assert from "node:assert/strict";
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE);
const browser = await chromium.launch({channel:"chromium", args:["--no-sandbox"]});
const page = await browser.newPage({viewport:{width:1440,height:960}});
page.setDefaultTimeout(10000);
const url = "http://127.0.0.1:5173/knowledge";
const button = name => page.getByRole("button",{name,exact:true});
const text = phrase => page.getByText(phrase,{exact:false}).first().waitFor();
const input = page.getByLabel("Search passages");
const errors = [];
page.on("pageerror", error => errors.push(error.message));
page.on("request", request => {
  if (request.method() === "POST" && !request.url().includes("/api/knowledge/")) errors.push("unexpected POST");
});
async function upload(name, content) {
  const chooser = page.waitForEvent("filechooser");
  await button("Upload file").click();
  await (await chooser).setFiles({name, mimeType:"text/plain",buffer:Buffer.from(content)});
}
async function save(title) {
  await page.getByLabel("Document title").fill(title);
  await page.getByRole("checkbox").check();
  await button("Add to collection").click();
}
async function search(question) {
  await input.fill(question);
  await button("Search").click();
}
const question = "How do I run requests concurrently?";
const source = "# FastAPI\n## Concurrent calls\nI used asyncio.gather in an async endpoint to run independent HTTP requests in parallel.";
const title = "Async patterns in FastAPI";
const rows = page.locator(".kb-row");
try {
  await page.goto(url);
  await text("Your collection is empty");
  await upload("wrong.csv","unsupported");
  await text("Choose a TXT");
  await upload("broken.pdf","invalid");
  await save("Broken");
  await text("Invalid PDF");
  await button("Cancel").click();
  await upload("api.md",source);
  await save(title);
  await text("indexed · 2 passages");
  await upload("api.md",source);
  await save(title);
  await text("already in your collection");
  assert.equal(await rows.count(),1);
  await button("Paste notes").click();
  await page.locator(".kb-body textarea").fill("I moved a slow API call outside the PostgreSQL transaction to reduce lock waits.");
  await save("Transaction boundaries");
  await text("Transaction boundaries indexed");
  await upload("deployment.txt","I deployed my application with Docker Compose and mounted a volume for local persistence.");
  await save("Docker Compose field notes");
  await text("Docker Compose field notes indexed");
  await search("What soil is best for growing roses?");
  await text("No relevant passages");
  await page.route("**/api/knowledge/search", route => route.fulfill({status:503,json:{detail:"Local embedding service unavailable. Try again shortly."}}),{times:1});
  await search(question);
  await text("Local embedding service unavailable");
  await button("Search").click();
  await text("asyncio.gather");
  await page.locator(".kb-results article button").first().click();
  await text("api.md");
  await page.keyboard.press("Escape");
  assert.ok(await page.locator(".kb-results article button").first().evaluate(el => el === document.activeElement));
  await page.reload();
  await rows.filter({hasText:title}).waitFor();
  assert.equal(await rows.count(),3);
  await page.getByLabel("Search within").selectOption({label:title});
  await search(question);
  await text("FastAPI / Concurrent calls");
  for (const theme of ["midnight-steel","warm-obsidian"]) {
    await page.evaluate(theme => {localStorage.setItem("postwave.theme",theme); document.documentElement.dataset.theme=theme;},theme);
    for (const [label,width,height] of [["desktop",1440,960],["mobile",390,844]]) {
      await page.setViewportSize({width,height});
      await page.evaluate(() => window.scrollTo(0,0));
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(350);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      if (label === "mobile") assert.ok(await page.evaluate(() =>
        document.querySelector(".shell-body").getBoundingClientRect().bottom <=
        document.querySelector(".mobile-bottom").getBoundingClientRect().top));
      await page.screenshot({path:"/shots/"+theme+"-"+label+".png",animations:"disabled"});
    }
  }
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.route("**/api/knowledge/documents/*", route => route.fulfill({status:503,json:{detail:"Could not delete. Try again."}}),{times:1});
  await rows.first().click();
  await button("Delete document").click();
  await button("Confirm deletion").click();
  await text("Could not delete");
  assert.equal(await rows.count(),3);
  await button("Cancel").click();
  for (let n=3;n>0;n--) {
    await rows.first().click();
    await button("Delete document").click();
    await button("Confirm deletion").click();
    await page.waitForFunction(n => document.querySelectorAll(".kb-row").length === n-1,n);
  }
  await text("Your collection is empty");
  assert.deepEqual(errors,[]);
  console.log("Knowledge browser workflow passed");
} catch (error) {
  console.error((await page.locator("body").innerText()).slice(-650),errors);
  throw error;
} finally { await browser.close(); }
