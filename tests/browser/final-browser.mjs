import { createRequire } from 'node:module';
import { mkdir, writeFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
const require = createRequire(import.meta.url);
const engines = require('/tools/node_modules/playwright');
const out = '/work/test-results/batch4';
await mkdir(out, { recursive: true });
const routes = ['/', '/studio', '/brand-dna', '/knowledge', '/planner', '/library', '/analytics', '/settings'];
const results = [];
for (const engine of ['chromium', 'firefox', 'webkit']) {
 const browser = await engines[engine].launch();
 try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  if (engine === 'chromium') await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('console', m => { if (['error','warning'].includes(m.type())) errors.push(m.text()); });
  let requests = 0;
  await page.route('**/api/**', r => { requests++; return r.abort(); });
  for (const width of [1920,1440,1280,1024,768,390,360]) {
   await page.setViewportSize({ width, height: 1000 });
   for (const path of routes) {
    await page.goto('http://127.0.0.1:5173' + path);
    await page.evaluate(() => document.fonts.ready);
    assert.equal(await page.locator('vite-error-overlay').count(),0);
    assert.equal(await page.locator('main h1:visible').count(),1, path);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),true, `${engine} overflow ${width} ${path}`);
    const clipped = await page.locator('.shell-header').evaluate(el => [...el.querySelectorAll('button,a,.header-location')].filter(e => e.checkVisibility()).filter(e => {const r=e.getBoundingClientRect();return r.right > innerWidth+1 || r.left<0}).map(e=>e.textContent));
    assert.deepEqual(clipped, [], `${engine} header ${width} ${path}`);
    if(engine==='chromium' && ['/','/studio'].includes(path)) { await page.waitForTimeout(600); await page.screenshot({path:`${out}/${path==='/'?'overview':'studio'}-${width}.png`,fullPage:true}); }
   }
  }
  await page.setViewportSize({width:390,height:400});
  await page.goto('http://127.0.0.1:5173/');
  await page.getByRole('button',{name:'Search pages',exact:true}).click();
  const input=page.getByRole('combobox');
  for(let i=0;i<7;i++) await input.press('ArrowDown');
  const selectedVisible=await page.locator('[role=option][aria-selected=true]').evaluate(el=>{const r=el.getBoundingClientRect(),p=el.parentElement.getBoundingClientRect();return r.bottom<=p.bottom+1 && r.top>=p.top-1});
  console.log(engine,'keyboard last option visible:',selectedVisible);
  if(process.env.BASELINE !== 'true') assert.ok(selectedVisible,'keyboard option must scroll into view');
  if(engine==='chromium') await page.screenshot({path:out+'/command-after.png'});
  assert.ok(await input.evaluate(e=>parseFloat(getComputedStyle(e).fontSize)>=16));
  await input.press('Escape');
  assert.equal(await page.getByRole('button',{name:'Search pages',exact:true}).evaluate(e=>e===document.activeElement),true);
  const font=await page.locator('#quick-idea').evaluate(e=>getComputedStyle(e).fontSize);
  console.log(engine,'mobile input font:',font);
  if(process.env.BASELINE !== 'true') assert.ok(parseFloat(font)>=16);
  await page.getByRole('button',{name:'Open navigation'}).click();
  await page.waitForTimeout(550);
  if(engine==='chromium') await page.screenshot({path:`${out}/mobile-navigation.png`});
  await page.setViewportSize({width:1440,height:1000});
  await page.waitForFunction(()=>!document.querySelector('.mobile-dialog').open);
  assert.notEqual(await page.evaluate(()=>document.body.style.overflow),'hidden');
  assert.equal(await page.evaluate(()=>document.activeElement.id),'main-content');
  for(let i=0;i<6;i++){await page.keyboard.press('Control+k');await page.keyboard.press('Escape');}
  await page.getByRole('button',{name:'Search pages',exact:true}).click();
  await input.fill('Brand');
  if(engine==='chromium') await page.screenshot({path:`${out}/command-palette.png`});
  await input.press('Enter');
  await page.getByRole('heading',{name:'Brand DNA',exact:true}).waitFor();
  await page.waitForTimeout(600);
  if(engine==='chromium') await page.screenshot({path:`${out}/future-feature.png`,fullPage:true});
  await page.getByRole('button',{name:'Collapse sidebar',exact:true}).click();
  await page.waitForTimeout(600);
  if(engine==='chromium') await page.screenshot({path:`${out}/sidebar-collapsed.png`,fullPage:true});
  for(let i=0;i<8;i++) await page.getByRole('button',{name:/^(Expand|Collapse) sidebar$/}).click();
  await page.getByRole('button',{name:'Expand sidebar',exact:true}).click();
  const nav=page.locator('.desktop-sidebar nav');
  await nav.getByRole('link',{name:'AI Studio',exact:true}).click();
  await page.locator('#idea').fill('A real project insight for the shared session.');
  await page.locator('#draft').fill('A draft that must survive navigation.');
  await page.locator('#audience').fill('Platform engineers');
  await page.locator('input[type=file]').setInputFiles({name:'pixel.png',mimeType:'image/png',buffer:await page.screenshot({clip:{x:0,y:0,width:2,height:2}})});
  await nav.getByRole('link',{name:'Overview',exact:true}).click();
  await page.locator('#quick-idea').fill('Another source brief worth writing about today.');
  await page.getByRole('button',{name:'Continue in AI Studio'}).click();
  await page.getByRole('button',{name:'Keep current work'}).click();
  await page.getByRole('button',{name:'Continue in AI Studio'}).click();
  await page.getByRole('button',{name:'Replace brief and continue'}).click();
  assert.equal(await page.locator('#draft').inputValue(),'A draft that must survive navigation.');
  assert.equal(await page.locator('#audience').inputValue(),'Platform engineers');
  assert.equal(await page.locator('.thumbnails img').count(),1);
  await page.getByRole('button',{name:'Copy text',exact:true}).click();
  await page.getByText(/Draft copied to clipboard\.|Clipboard access failed\./).waitFor();
  const clipboardMessage=await page.locator('.feedback').allTextContents();
  if(engine==='chromium') assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),'A draft that must survive navigation.');
  console.log(engine,'clipboard feedback:',clipboardMessage);
  await page.goto('http://127.0.0.1:5173/not-a-page');
  await page.getByRole('heading',{name:/This page/}).waitFor();
  await page.getByRole('link',{name:'Open AI Studio',exact:true}).click();
  assert.equal(new URL(page.url()).pathname,'/studio');
  await page.emulateMedia({reducedMotion:'reduce'});
  assert.equal(await page.locator('.cursor-accent').evaluate(e=>getComputedStyle(e).display),'none');
  assert.equal(requests,0);
  assert.deepEqual(errors,[]);
  results.push({engine,version:browser.version(),routes:8,widths:7,selectedVisible,mobileFont:font,clipboardMessage,status:'passed'});
 } finally {await browser.close();}
}
await writeFile(`${out}/cross-browser.json`,JSON.stringify(results,null,2));
console.log('PASS cross-browser matrix',JSON.stringify(results));



