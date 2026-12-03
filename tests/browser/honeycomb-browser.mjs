import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import assert from "node:assert/strict";
const require = createRequire(import.meta.url), engines = require("/tools/node_modules/playwright");
const out = process.env.EVIDENCE_DIR || "/evidence", base = "http://127.0.0.1:5173";
await mkdir(out, { recursive: true });
const results = [], routes = ["/", "/studio", "/brand-dna", "/knowledge", "/planner", "/library", "/analytics", "/settings"];
for (const engine of ["chromium", "firefox", "webkit"]) {
  const browser = await engines[engine].launch();
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    const errors = []; let api = 0;
    page.on("pageerror", e => errors.push(e.message));
    await page.route("**/api/**", r => { api++; return r.abort(); });
    const settle = () => page.evaluate(async () => { await document.fonts.ready; await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))); });
    const capture = async name => { if (engine === "chromium") { await settle(); await page.screenshot({ path: `${out}/${name}.png`, fullPage: true }); } };
    for (const theme of ["midnight-steel", "warm-obsidian"]) {
      await page.goto(base);
      await page.evaluate(async t => (await import("/src/lib/theme.js")).setTheme(t), theme);
      for (const width of [1920,1440,1280,1024,768,390,360]) {
        await page.setViewportSize({ width, height: width < 768 ? 844 : 1000 }); await settle();
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${engine} ${theme} ${width}`);
        assert.equal(await page.locator(".honeycomb .hex-node").count(), 7);
        assert.equal(await page.locator(".desktop-sidebar,.cursor-accent").count(), 0);
        if (width >= 1024) {
          const dock = await page.locator(".quiet-dock").boundingBox(), main = await page.locator("main").boundingBox();
          assert.equal(dock.width, 60); assert.equal(dock.x, 20); assert(main.x >= 112);
          assert(Math.abs(dock.y + dock.height / 2 - 500) < 1);
          const geometry = await page.locator(".honeycomb").evaluate(el => { const field=el.getBoundingClientRect();return [...el.querySelectorAll(".hex-node")].map(n=>{const r=n.getBoundingClientRect();return {id:n.dataset.node,x:(r.x-field.x)/field.width,y:(r.y-field.y)/field.height,position:getComputedStyle(n).position}}); });
          for (const node of geometry) assert.equal(node.position,"absolute");
          assert(Math.abs(geometry.find(n=>n.id==='studio').x-.344)<.001);
          assert(Math.abs(geometry.find(n=>n.id==='brand-dna').y-.02)<.001);
          assert(Math.abs(geometry.find(n=>n.id==='library').y-.594)<.001);
        } else assert.equal(await page.locator(".quiet-dock").isVisible(), false);
        if ([1440,390].includes(width)) await capture(`overview-${theme}-${width}`);
        results.push(`${engine} ${theme} ${width} geometry/overflow/navigation`);
      }
    }
    await page.setViewportSize({width:1440,height:1000}); await page.goto(base); await settle();
    const before = await page.locator(".signature-workspace").boundingBox();
    for (const label of ["Brand DNA","Content Library","AI Studio","Settings","Overview","Knowledge Base"]) {
      await page.locator(".quiet-dock").getByRole("link",{name:label,exact:true}).hover();
      assert.equal(await page.locator(".dock-link[data-engaged]").count(),1);
      assert.equal(await page.locator(".dock-link[data-engaged] .dock-label").innerText(),label);
      assert.equal(await page.locator(".dock-label:visible").count(),1);
    }
    await page.waitForTimeout(220);
    assert.equal(await page.locator('.dock-link[aria-label="Overview"]').evaluate(e=>getComputedStyle(e).opacity),'0.6');
    assert.deepEqual(await page.locator(".signature-workspace").boundingBox(),before);
    await capture("dock-hover-dimming");
    await page.mouse.move(900,100); assert.equal(await page.locator('.dock-link[data-engaged]').count(),0);
    await page.keyboard.press("Tab"); await page.locator('.dock-link[aria-label="Overview"]').focus();
    assert.equal(await page.locator('.dock-link[data-engaged]').getAttribute('aria-label'),'Overview');
    await page.keyboard.press("ArrowDown"); assert.equal(await page.locator(':focus').getAttribute('aria-label'),'AI Studio');
    await capture("dock-keyboard"); await page.keyboard.press('Escape'); assert.equal(await page.locator('.dock-link[data-engaged]').count(),0);
    await page.keyboard.press('Enter'); await page.waitForURL('**/studio');
    await page.goBack(); await page.waitForURL(base+'/'); await page.goForward(); await page.waitForURL('**/studio');
    await page.locator('.dock-link[aria-label="Overview"]').click(); await page.waitForURL(base+'/');
    for (const kind of ['brand-dna','knowledge','planner','library','analytics','settings']) {
      await page.locator(`[data-node="${kind}"] .hex-hit`).hover();
      await page.waitForFunction(kind => Number(getComputedStyle(document.querySelector(`[data-node="${kind}"] .energized-light`)).opacity) > .99, kind, {timeout:3000});
      const hoverState = await page.locator(`[data-node="${kind}"]`).evaluate(e=>({opacity:getComputedStyle(e.querySelector('.energized-light')).opacity,hover:e.matches(':hover'),fine:matchMedia('(hover:hover) and (pointer:fine)').matches}));
      assert(Number(hoverState.opacity) > .99, `${engine} ${kind} ${JSON.stringify(hoverState)}`);
      assert.deepEqual(await page.locator('.signature-workspace').boundingBox(),before);
    }
    await capture('hex-hover');
    await page.mouse.move(900,100); await page.keyboard.press('Tab'); await page.locator('[data-node="brand-dna"]').focus();
    assert.equal(await page.locator('[data-node="brand-dna"] .energized-light').evaluate(e=>getComputedStyle(e).opacity),'1');
    await capture('hex-keyboard');
    for(const theme of ['midnight-steel','warm-obsidian']){
      await page.evaluate(async t=>(await import('/src/lib/theme.js')).setTheme(t),theme);
      await page.locator('.shell-search').focus();
      if(engine==='chromium') await page.locator('[data-node="studio"]').screenshot({path:`${out}/central-${theme}.png`});
    }
    await page.locator('#quick-idea').fill('A concrete lesson about making deployment tradeoffs visible.');
    await capture('composer-entered'); await page.getByRole('button',{name:'Continue in Studio',exact:true}).click();
    await page.waitForURL('**/studio'); assert.match(await page.locator('#idea').inputValue(),/tradeoffs/);
    await page.getByRole('button',{name:'Write a draft manually'}).click();
    await page.locator('#draft').fill('A manual draft to protect.');await page.locator('#style').selectOption('Storytelling');await page.locator('#audience').fill('Engineers');
    await page.locator('input[type=file]').setInputFiles({name:'preview.png',mimeType:'image/png',buffer:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aZPkAAAAASUVORK5CYII=','base64')});
    await page.locator('.dock-link[aria-label="Overview"]').click();await page.locator('#quick-idea').fill('Another grounded experience about simplifying delivery.');
    await page.getByRole('button',{name:'Continue in Studio',exact:true}).click();await page.locator('.brief-dialog[open]').waitFor();await capture('replacement-confirmation');
    await page.getByRole('button',{name:'Keep current work'}).click();assert.equal(await page.locator('#idea').inputValue(),'A concrete lesson about making deployment tradeoffs visible.');
    await page.getByRole('button',{name:'Continue in Studio',exact:true}).click();await page.getByRole('button',{name:'Replace brief and continue'}).click();await page.waitForURL('**/studio');
    assert.equal(await page.locator('#draft').inputValue(),'A manual draft to protect.');assert.equal(await page.locator('#style').inputValue(),'Storytelling');assert.equal(await page.locator('#audience').inputValue(),'Engineers');assert.equal(await page.locator('.thumbnails img').count(),1);await capture('studio-safe-transfer');
    await page.keyboard.press('Control+k');await page.locator('.command-dialog[open]').waitFor();await page.getByRole('combobox',{name:'Search pages'}).fill('Settings');await page.keyboard.press('Enter');await page.waitForURL('**/settings');await page.getByRole('button',{name:/Midnight Steel/}).click();
    await page.locator('.dock-link[aria-label="AI Studio"]').click();assert.equal(await page.locator('#draft').inputValue(),'A manual draft to protect.');
    await page.locator('.dock-link[aria-label="Overview"]').click();await page.locator('.dock-link[aria-label="Overview"]').focus();await page.setViewportSize({width:1440,height:500});
    assert.equal(await page.locator('.quiet-dock').isVisible(),false);await page.waitForFunction(()=>document.activeElement?.id==='main-content',null,{timeout:3000});await capture('short-desktop');
    await page.setViewportSize({width:390,height:844});await page.getByRole('button',{name:'More',exact:true}).click();await page.locator('#mobile-navigation[open]').waitFor();assert.equal(await page.locator('#mobile-navigation nav a').count(),9);assert.equal(await page.evaluate(()=>document.body.style.overflow),'hidden');await capture('mobile-navigation');
    await page.keyboard.press('Escape');assert.equal(await page.locator(':focus').innerText(),'More');
    await page.getByRole('button',{name:'More',exact:true}).click();await page.setViewportSize({width:1440,height:1000});await page.locator('#mobile-navigation[open]').waitFor({state:'detached'});assert.equal(await page.locator(':focus').getAttribute('id'),'main-content');
    await page.emulateMedia({reducedMotion:'reduce'});assert.equal(await page.locator('.hex-node').first().evaluate(e=>getComputedStyle(e).transitionDuration),'0s');
    for(const path of [...routes,'/not-a-page']){await page.goto(base+path);assert.equal(await page.locator('main h1:visible').count(),1);assert.equal(await page.locator('vite-error-overlay').count(),0);}
    assert.equal(api,0);assert.deepEqual(errors,[]);results.push(`${engine} rapid hover, keyboard, history, composer protection, images/settings, command, responsive focus, reduced motion, direct routes, zero API calls`);
  } finally { await browser.close(); }
}
await writeFile(`${out}/honeycomb-results.json`,JSON.stringify(results,null,2));console.log(`PASS ${results.length} Honeycomb/shell check groups`);
