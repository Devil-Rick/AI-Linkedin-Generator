import { createRequire } from 'node:module';
import assert from 'node:assert/strict';
import { writeFile } from 'node:fs/promises';
const { chromium, firefox, webkit } = createRequire(import.meta.url)('/tools/node_modules/playwright');
const evidence = process.env.EVIDENCE_DIR || '/evidence';
const themes = ['midnight-steel', 'warm-obsidian'];
const routes = ['/', '/studio', '/brand-dna', '/knowledge', '/planner', '/library', '/analytics', '/settings', '/missing'];
const results = [];
for (const [name, engine] of Object.entries({ chromium, firefox, webkit })) {
  const browser = await engine.launch();
  const context = await browser.newContext();
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  let calls = 0;
  await page.route('**/api/**', async route => {
    calls++;
    const candidates = ['gemini', 'groq'].map((provider, i) => ({id: provider, provider, model: `${provider}-fixture`, post: `A useful lesson from building a small product: write down the decision before writing the code.\n\nA shared brief helped our team agree on the problem. Next time, we will keep that brief beside the work.`, overall_score: 7+i, review: {candidate_id: provider, scores: {grounding:8,audience_fit:8,hook:7,readability:9,actionability:8}, rationale:'The draft stays close to the source and offers a clear practical takeaway.', improvements:['Explain one specific decision from your experience.'], concerns:['Check that the team experience accurately reflects your source.']}}));
    await route.fulfill({contentType:'application/json',body:JSON.stringify({post:candidates[1].post,candidates,selected_candidate_id:'groq',recommended_candidate_id:'groq',judge_status:'reviewed',judge_model:'fixture-judge',warnings:[]})});
  });
  for (const theme of themes) {
    await page.goto('http://127.0.0.1:5173/settings');
    await page.evaluate(t => localStorage.setItem('postwave.theme',t), theme);
    for (const width of [1920,1440,1280,1024,768,390,360]) {
      await page.setViewportSize({width,height:900});
      for (const route of routes) {
        await page.goto(`http://127.0.0.1:5173${route}`);
        await page.evaluate(() => document.fonts.ready);
        assert.equal(await page.locator('html').getAttribute('data-theme'),theme);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${name} ${theme} ${width} ${route} overflow`);
        if (name==='chromium' && (width===1440 || (width===390 && route==='/studio'))) await page.screenshot({path:`${evidence}/${theme}-${route.slice(1)||'overview'}-${width}.png`,fullPage:true});
        results.push({name,theme,width,route});
      }
      await page.keyboard.press('Control+k');
      await page.getByRole('combobox').waitFor();
      for(let i=0;i<7;i++) await page.keyboard.press('ArrowDown');
      assert.ok(await page.locator('[aria-selected=true]').evaluate(e=>{const r=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect();return r.top>=p.top-1&&r.bottom<=p.bottom+1}));
      if(name==='chromium'&&width===1440) await page.screenshot({path:`${evidence}/palette-${theme}.png`});
      await page.getByRole('combobox').fill('no such page');
      await page.getByText(/No matching pages/).waitFor();
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('dialog[open]').count(),0);
    }
    await page.setViewportSize({width:1440,height:1000});
    await page.goto('http://127.0.0.1:5173/studio');
    await page.getByRole('button',{name:'A lesson learned'}).click();
    await page.getByRole('button',{name:'Generate & compare'}).click();
    await page.locator('.review-details').waitFor();
    assert.equal(await page.locator('.candidate-card[data-energy=selected]').count(),1);
    if(name==='chromium') {
      await page.screenshot({path:`${evidence}/studio-populated-${theme}.png`,fullPage:true});
      await page.locator('.candidate-card[data-energy=selected]').screenshot({path:`${evidence}/candidate-${theme}.png`});
      await page.locator('.judge-panel').screenshot({path:`${evidence}/judge-${theme}.png`});
    }
    for(const width of [1920,1440,1280,1024,768,390,360]) {
      await page.setViewportSize({width,height:800});
      await page.locator('.candidate-card details').first().evaluate(e=>e.open=true);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      if(name==='chromium'&&width===390) await page.screenshot({path:`${evidence}/studio-mobile-populated-${theme}.png`,fullPage:true});
    }
  }
  assert.equal(calls,2, 'Only explicit fixture generations may make requests');
  assert.deepEqual(errors,[]);
  await browser.close();
}
await writeFile(`${evidence}/editorial-results.json`,JSON.stringify(results,null,2));
console.log(`${results.length} route/theme/viewport checks passed across three engines; populated Studio and palette checks passed.`);
