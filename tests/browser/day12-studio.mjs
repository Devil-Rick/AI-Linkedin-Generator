import assert from "node:assert/strict";
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE);
const browser = await chromium.launch({channel:"chromium",args:["--no-sandbox"]});
const page = await browser.newPage({viewport:{width:1440,height:1000}});
page.setDefaultTimeout(7500);
const base = "http://127.0.0.1:5173";
const api = page.request;
const counts = async () => (await api.get(base+"/api/fixture/counts")).json();
const btn = name => page.getByRole("button",{name,exact:true});
const draft = page.locator("#draft");
const kb = page.getByLabel("Use Knowledge Base");
const allow = page.getByLabel(/Allow sending/);
const brief = "I moved an API call outside a PostgreSQL transaction. I still haven't measured the impact on lock waits.";
const saved = () => page.locator(".save-indicator").filter({hasText:/^Saved$/}).waitFor();
const errors = [];
page.on("pageerror", e => errors.push(e.message));
async function shots(label, target) {
  for (const theme of ["midnight-steel","warm-obsidian"]) {
    await page.evaluate(t=>{localStorage.setItem("postwave.theme",t);document.documentElement.dataset.theme=t;},theme);
    for (const width of [1440,390]) {
      await page.setViewportSize({width,height:width===390?844:1000});
      await page.evaluate(()=>document.fonts.ready);
      await target.evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
      await page.waitForTimeout(350);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.screenshot({path:"/shots/"+label+"-"+theme+"-"+width+".png"});
    }
  }
  await page.setViewportSize({width:1440,height:1000});
}
try {
  if (process.env.STUDIO_READ_ONLY) {
    await page.route("**/api/**", route => route.request().method() === "GET" ? route.continue() : route.abort());
    await page.goto(base+"/studio");
    await kb.waitFor();
    assert(!await kb.isChecked());
    await page.getByText("Manage Brand DNA").waitFor();
    await page.mouse.move(90,100);
    const cursor = page.locator(".precision-cursor");
    assert.equal(await cursor.getAttribute("data-state"),"rest");
    await page.mouse.down();
    assert.equal(await cursor.getAttribute("data-state"),"pressed");
    assert.match(await page.locator(".precision-ring").evaluate(el=>getComputedStyle(el).transitionDuration),/0.06s/);
    await page.mouse.up();
    await page.locator("#idea").hover();
    assert.equal(await cursor.isVisible(),false);
    await shots("normal",page.locator(".studio-knowledge"));
    await kb.focus();
    await page.keyboard.press("Space");
    await page.getByLabel("Knowledge sources").selectOption("some");
    await page.getByRole("group",{name:"Choose documents"}).waitFor();
    await page.emulateMedia({reducedMotion:"reduce"});
    await page.mouse.move(90,100);
    assert.equal(await cursor.isVisible(),false);
    assert.deepEqual(errors,[]);
    console.log("Normal Studio read-only, cursor and both themes passed");
  } else {
  const initial = await counts();
  assert.equal(typeof initial.grounded,"number");
  const profile = await (await api.get(base+"/api/brand-dna")).json();
  if (!profile) assert((await api.put(base+"/api/brand-dna",{data:{name:"Studio fixture",enabled:true,
    expected_version:0,settings:{explicit:{tone:"direct",detail:"technical"}}}})).ok());
  await page.goto(base+"/studio");
  const start = await counts();
  assert(!await kb.isChecked());
  await page.locator("#idea").fill(brief);
  await kb.check();
  await page.getByLabel("Knowledge sources").selectOption("some");
  assert(await btn("Generate & compare").isDisabled());
  await page.getByLabel("Transaction notes").check();
  await shots("scope",page.locator(".studio-knowledge"));
  const sent = page.waitForRequest(r=>r.url().endsWith("/generate-post/stream"));
  await btn("Generate & compare").click();
  assert.equal((await sent).postDataJSON().document_ids.length,1);
  await page.getByText("Searching for relevant knowledge").waitFor();
  await page.locator(".workflow-progress").evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
  await page.screenshot({path:"/shots/retrieval.png"});
  await api.post(base+"/api/fixture/resume");
  await page.locator(".draft-sources summary").click();
  await page.locator(".draft-sources blockquote").waitFor();
  await shots("sources",page.locator(".draft-sources"));
  const edit = (await draft.inputValue()) + " I will compare traces.";
  await draft.fill(edit);
  // An expired receipt is rejected by the real API. Keep the original in this tab for retry.
  await page.route("**/api/drafts", route => {
    const data = route.request().postDataJSON();
    data.comparison.knowledge.receipt = "0".repeat(64);
    return route.continue({postData:JSON.stringify(data)});
  }, {times:1});
  await btn("Save draft").click();
  await page.getByRole("alert").filter({hasText:/Copy unsaved text/}).waitFor();
  await page.screenshot({path:"/shots/invalid-receipt.png"});
  assert.equal(await draft.inputValue(), edit);
  assert(await btn("Save draft").isEnabled());
  await btn("Save draft").click();
  await page.waitForURL(/draft=/);
  const url = page.url();
  const endpoint = base+"/api/drafts/"+new URL(url).searchParams.get("draft");
  const original = await (await api.get(endpoint)).json();
  const knowledge = original.comparison.knowledge;
  assert.equal(original.comparison.applied_style.preferences.tone,"direct");
  assert.equal(knowledge.outcome,"applied");
  assert(!JSON.stringify(knowledge).includes("PostgreSQL keeps"));
  assert.equal(knowledge.settings.top_k,6);
  const generated = await counts();
  assert.deepEqual(generated,{gemini:start.gemini+1,groq:start.groq+1,judge:start.judge+1,searches:start.searches+1,grounded:start.grounded+3});
  await page.reload();
  await allow.waitFor();
  assert.equal(await draft.inputValue(),edit);
  assert.deepEqual(await counts(),generated);
  assert(await btn("Refine").isDisabled());
  await allow.check();
  // Hold a synthetic preview across a newer edit. The stale result cannot open a dialog.
  let release, entered;
  const hold = new Promise(resolve => { release = resolve; });
  const waiting = new Promise(resolve => { entered = resolve; });
  await page.route("**/api/refine", async route => {
    entered();
    await hold;
    await route.fulfill({json:{candidate_id:"draft-a",status:"preview_available",preview:"Stale preview",warnings:[]}}).catch(()=>{});
  }, {times:1});
  await btn("Refine").click();
  await btn("Make it more concise").click();
  await waiting;
  await draft.fill(edit+" Newer.");
  release();
  await draft.fill(edit);
  assert.equal(await btn("Accept revision").count(),0);
  for (const action of ["Discard","Accept revision"]) {
    await btn("Refine").click();
    await btn("Make it more concise").click();
    await btn(action).click();
    assert.equal((await draft.inputValue())===edit,action==="Discard");
  }
  await btn("Review current draft").click();
  await page.getByText(/Review ready/).first().waitFor();
  await btn("Save draft").click();
  await saved();
  await btn("History").click();
  await page.getByText(/^Revision 1 /).click();
  await btn("Confirm restore").click();
  await page.getByText("Saved revision restored.").waitFor();
  assert.equal(await draft.inputValue(),edit);
  const restored = await (await api.get(endpoint)).json();
  assert.deepEqual(restored.comparison.knowledge,knowledge);
  const final = await counts();
  assert.deepEqual(final,{...generated,gemini:generated.gemini+2,judge:generated.judge+1,grounded:generated.grounded+3});
  assert.equal((await api.patch(endpoint,{data:{expected_version:1,editor_text:"stale"}})).status(),409);
  const bad = structuredClone(knowledge);
  bad.references[0].content_sha256 = "0".repeat(64);
  const review = {...restored.generation_brief,post:edit,knowledge:bad};
  assert.equal((await api.post(base+"/api/review-post",{data:review})).status(),422);
  assert.equal((await api.post(base+"/api/knowledge/references",{data:bad})).status(),422);
  const ref = {brief:restored.generation_brief,editor:edit,candidate_id:"draft-a",intention:"Improve clarity",knowledge};
  assert.equal((await api.post(base+"/api/refine",{data:{...ref,knowledge:bad}})).status(),422);
  assert((await api.delete(base+"/api/knowledge/documents/"+knowledge.references[0].document_id)).ok());
  await page.reload();
  await page.locator(".draft-sources [role=alert]").waitFor();
  assert.equal(await draft.inputValue(),edit);
  await btn("History").click();
  await page.getByText(/^Revision 1 /).waitFor();
  await btn("Close").click();
  assert.equal((await api.post(base+"/api/refine",{data:ref})).status(),409);
  assert.equal((await api.post(base+"/api/review-post",{data:{...review,knowledge}})).status(),409);
  assert.deepEqual(await counts(),final);
  await page.locator(".draft-sources").evaluate(el=>el.scrollIntoView({block:"center",behavior:"instant"}));
  await page.screenshot({path:"/shots/deleted.png"});
  for (const [enabled,source,status] of [[false,brief,"Generated without Knowledge Base."],
    [true,brief,"No relevant passages found."],[true,"Offline fixture "+brief,"Knowledge Base unavailable."]]) {
    await page.goto(base+"/studio");
    await page.locator("#idea").fill(source);
    if(enabled) await kb.check();
    await btn("Generate & compare").click();
    await page.getByText(status,{exact:false}).first().waitFor();
    assert(await draft.inputValue());
  }
  const remaining = await (await api.get(base+"/api/knowledge/documents")).json();
  assert.equal(remaining.length,1);
  assert.equal(remaining[0].title,"Office lease");
  assert((await api.delete(base+"/api/knowledge/documents/"+remaining[0].id)).ok());
  await page.goto(base+"/studio");
  await page.locator("#idea").fill(brief);
  await kb.check();
  await btn("Generate & compare").click();
  await page.getByText(/No documents in this collection/).waitFor();
  assert.deepEqual(errors,[]);
  console.log("Studio lifecycle passed",start,final,await counts());
  }
} catch(error) {
  console.log((await page.locator("body").innerText()).slice(-1000), errors);
  throw error;
} finally {await browser.close();}
