import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {mkdir} from "node:fs/promises";
import {randomUUID} from "node:crypto";
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE);
const browser=await chromium.launch({channel:"chromium",args:["--no-sandbox"]});
const base="http://127.0.0.1:5173";
const folder="docs/development/day-09-screenshots";
const page=await browser.newPage({viewport:{width:1440,height:960}});
page.setDefaultTimeout(9000);
const button=name=>page.getByRole("button",{name,exact:true});
const saved=()=>page.locator(".save-indicator").filter({hasText:/^Saved$/}).waitFor();
const calls=[];
page.on("request",req=>{if(/\/api\/(generate-post|refine|review-post)/.test(req.url()))calls.push(req.url());});
const request=page.request;
const form={learning_text:"A checklist for release notes.",audience:"Engineers",style:"Practical"};
try {
  await page.goto(base+"/studio");
  await button("Write a draft manually").click();
  await page.locator("#draft").fill("A release checklist");
  let release, entered;
  const waiting=new Promise(resolve=>entered=resolve);
  const gate=new Promise(resolve=>release=resolve);
  let creates=0;
  await page.route("**/api/drafts",async route=>{
    creates++;
    const response=await route.fetch(); entered(); await gate; await route.fulfill({response});
  });
  await button("Save draft").click(); await waiting;
  assert(await button("Save draft").isDisabled());
  await page.locator("#draft").fill("The release checklist now includes a rollback owner.");
  release(); await page.waitForURL(/draft=/);
  await page.locator(".save-indicator").filter({hasText:"Unsaved"}).waitFor();
  await page.unroute("**/api/drafts"); assert.equal(creates,1);
  await button("Save draft").click(); await saved();
  await page.reload(); await saved();
  assert.match(await page.locator("#draft").inputValue(),/rollback owner/);
  const id=new URL(page.url()).searchParams.get("draft");
  const url=base+"/api/drafts/"+id;
  const detail=await (await request.get(url)).json();
  await request.patch(url,{data:{expected_version:detail.version,title:"Release checklist"}});
  await page.locator("#draft").fill("Local conflict copy"); await button("Save draft").click();
  await button("Open latest saved version").click(); await button("Cancel").click();
  assert.equal(await page.locator("#draft").inputValue(),"Local conflict copy");
  await button("Open latest saved version").click(); await button("Continue without saving").click(); await saved();
  await button("Start fresh").click();
  await page.locator("#idea").fill(form.learning_text);
  await request.post(base+"/api/fixture/release");
  await button("Generate & compare").click(); await page.locator("#draft").waitFor();
  const original=await page.locator("#draft").inputValue();
  await page.locator("#draft").fill("We made the release checklist easier to review.");
  await button("Refine").click(); await button("Make it more concise").click(); await button("Accept revision").click();
  await button("Review current draft").click(); await page.getByText("Draft kept. Judge review is unavailable.").waitFor();
  await button("Save draft").click(); await saved();
  const generatedId=new URL(page.url()).searchParams.get("draft");
  const generated=await (await request.get(base+"/api/drafts/"+generatedId)).json();
  assert.equal(generated.comparison.post,original);
  assert(generated.latest_manual_review);
  const before=calls.length; assert.equal(before,3);
  await page.locator("#audience").fill("New audience");
  await page.locator('a[href="/library"]:visible').first().click();
  await button("Open in Studio").first().click();
  await button("Save changes").click();
  await page.waitForURL(/studio\?draft=/); await saved();
  await page.getByText(/Previous scores and suggestions/).waitFor();
  await page.locator('a[href="/library"]:visible').first().click();
  const search=page.getByRole("searchbox"); await search.fill("Release checklist");
  const row=page.locator(".library-row").first();
  await row.getByRole("button",{name:"Rename"}).click();
  await page.getByLabel("Draft title").fill("Writing a safer release checklist");
  await page.getByRole("dialog").getByRole("button",{name:"Rename"}).click();
  await row.getByText("Writing a safer release checklist").waitFor();
  await row.getByRole("button",{name:"Delete"}).click(); await button("Cancel").click();
  await row.getByRole("button",{name:"Delete"}).click(); await page.getByRole("dialog").getByRole("button",{name:"Delete"}).click();
  await page.getByText("No drafts match your search.").waitFor();
  await page.locator('a[href="/studio"]:not(.dock-new):visible').first().click();
  await button("Start fresh").click();
  await button("Write a draft manually").click();
  await page.locator("#draft").fill("A note awaiting confirmation");
  let committedId;
  await page.route("**/api/drafts", async route=>{
    const response=await route.fetch();
    committedId=(await response.json()).id;
    await route.abort();
  },{times:1});
  await button("Start fresh").click(); await button("Save changes").click();
  await page.getByRole("dialog").getByRole("alert").waitFor();
  await button("Cancel").click();
  await page.locator("#draft").fill("A revised note awaiting confirmation");
  await button("Save draft").click(); await saved();
  assert.equal(new URL(page.url()).searchParams.get("draft"),committedId);
  assert.equal((await (await request.get(base+"/api/drafts/"+committedId)).json()).version,2);
  await page.locator('a[href="/library"]:visible').first().click();
  const entries=[
    ["What made the handoff work","We moved the handoff notes into the change itself, while the decisions were still fresh."],
    ["A smaller first release","Three conversations with support changed which part of the reporting tool we shipped first."],
    ["Reviewing the rollback plan","Before Friday's release, we gave the rollback checklist to someone outside the project."],
    ["An afternoon with the support queue","I spent an afternoon reading the requests that never reached our planning board."],
    ["The first useful prototype","Our first prototype answered one question about the intake form."],
    ["Notes from a design review","We left the review with two decisions and one question for the next interview."],
    ["A better onboarding example","One realistic example made the setup guide easier to follow."],
    ["Where the build slowed down","The most useful build metric was the time between changing a line and seeing its result."],
    ["Writing for the next maintainer","I rewrote the migration note after watching a teammate follow it without my help."]];
  for(const [title,editor_text] of entries) assert.equal((await request.post(base+"/api/drafts",{data:{create_key:randomUUID(),title,editor_text,form}})).status(),201);
  await search.fill(""); await button("Next").click();
  await page.getByText("Page 2",{exact:true}).waitFor(); await button("Previous").click();
  await mkdir(folder,{recursive:true});
  for(const theme of ["midnight-steel","warm-obsidian"]) for(const mobile of [false,true]){
    await page.setViewportSize(mobile?{width:390,height:844}:{width:1440,height:960});
    await page.evaluate(theme=>localStorage.setItem("postwave.theme",theme),theme);
    await page.reload(); await page.locator(".library-row").first().waitFor();
    await page.evaluate(()=>document.fonts.ready);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const size=mobile?"mobile":"desktop";
    await page.screenshot({path:folder+"/"+theme+"-"+size+".png"});
    await page.locator(".library-row").first().getByRole("button",{name:"Open in Studio"}).click();
    await saved();
    await page.evaluate(()=>window.scrollTo(0,0));
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.screenshot({path:folder+"/studio-"+theme+"-"+size+".png"});
    await page.goto(base+"/library");
  }
  assert.equal(calls.length,before);
  console.log("Studio, Library, conflict, pending edit, provider boundaries and eight screenshots passed.");
} finally {await browser.close();}
