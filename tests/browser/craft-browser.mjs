import { createRequire } from 'node:module';
import assert from 'node:assert/strict';
import { writeFile } from 'node:fs/promises';
const engines = createRequire(import.meta.url)('/tools/node_modules/playwright');
const out = process.env.EVIDENCE_DIR || '/evidence', results = [];
for (const name of ['chromium', 'firefox', 'webkit']) {
  const browser = await engines[name].launch();
  const page = await browser.newPage({viewport:{width:1440,height:1000}});
  let calls = 0;
  await page.route('**/api/**', r => { calls++; return r.abort(); });
  for (const theme of ['midnight-steel','warm-obsidian']) {
    await page.goto('http://127.0.0.1:5173/');
    await page.evaluate(async t => (await import('/src/lib/theme.js')).setTheme(t),theme);
    await page.emulateMedia({reducedMotion:'reduce'});
    await page.locator('[data-node=studio]').focus();
    assert.equal(await page.locator('[data-node=studio] .geometric-illustration').evaluate(e=>getComputedStyle(e).transform),'none');
    assert.equal(await page.locator('[data-node=studio] .energized-light').evaluate(e=>getComputedStyle(e).opacity),'1');
    const contrast = await page.evaluate(() => {
      const s=getComputedStyle(document.documentElement), rgb=n=>s.getPropertyValue('--color-'+n).trim().split(/\s+/).map(Number);
      const lum=a=>a.map(x=>x/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4).reduce((sum,x,i)=>sum+x*[.2126,.7152,.0722][i],0);
      const ratio=(a,b)=>(Math.max(lum(a),lum(b))+.05)/(Math.min(lum(a),lum(b))+.05);
      const opacity=Number(getComputedStyle(document.querySelector('[data-node=knowledge]')).opacity), canvas=rgb('canvas');
      const composite=color=>color.map((v,i)=>v*opacity+canvas[i]*(1-opacity));
      return {body:ratio(rgb('text'),rgb('surface')),muted:ratio(rgb('muted'),rgb('elevated')),subtle:ratio(rgb('subtle'),rgb('material-top')),dimmedCaption:ratio(composite(rgb('subtle')),composite(rgb('material-top'))),primary:ratio(rgb('on-accent'),rgb('accent')),control:ratio(rgb('control-border'),rgb('surface'))};
    });
    for(const [role,value] of Object.entries(contrast)) assert.ok(value >= (role==='control'?3:4.5),`${name} ${theme} ${role}: ${value}`);
    assert.equal(await page.locator('.honeycomb svg:not([aria-hidden=true])').count(),0);
    await page.emulateMedia({reducedMotion:'no-preference'});
    await page.keyboard.press('Tab');
    await page.locator('[data-node=studio]').focus();
    assert.equal(await page.locator('[data-node=studio] .geometric-illustration').evaluate(e=>getComputedStyle(e).transform),'none');
    await page.getByRole('button',{name:'Search pages',exact:true}).click();
    await page.getByRole('combobox').waitFor();
    await page.keyboard.press('Shift+Tab');
    assert.equal(await page.getByRole('button',{name:'Close quick navigation'}).evaluate(e=>e===document.activeElement),true);
    await page.keyboard.press('Tab');
    assert.equal(await page.getByRole('combobox').evaluate(e=>e===document.activeElement),true);
    await page.keyboard.press('Escape');
    assert.equal(await page.getByRole('button',{name:'Search pages',exact:true}).evaluate(e=>e===document.activeElement),true);
    for(const viewport of [{width:390,height:400},{width:390,height:620},{width:1024,height:500}]) {
      await page.setViewportSize(viewport);
      await page.getByRole('button',{name:'More',exact:true}).click();
      const dialog=page.getByRole('dialog');await dialog.waitFor();
      assert.ok(await dialog.evaluate(e=>e.scrollHeight>0&&e.getBoundingClientRect().bottom<=innerHeight+1));
      await dialog.getByRole('link',{name:'Settings',exact:true}).click();
      await page.getByRole('heading',{name:'Appearance'}).waitFor();
      assert.equal(await page.locator('dialog[open]').count(),0);
      assert.equal(await page.locator('#idea').isVisible(),false);
    }
    await page.setViewportSize({width:1440,height:1000});
    results.push({engine:name,theme,contrast});
  }
  assert.equal(calls,0);
  await browser.close();
}
await writeFile(`${out}/craft-results.json`,JSON.stringify(results,null,2));
console.log('PASS 6 engine/theme groups: reduced-motion and keyboard geometry, contrast bounds, decorative SVGs, practical Tab trap/return focus, short-height navigation, hidden Studio, zero API requests.');
