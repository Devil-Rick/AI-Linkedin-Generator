import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import assert from "node:assert/strict";
const require = createRequire(import.meta.url);
const engines = require("/tools/node_modules/playwright");
const out = process.env.EVIDENCE_DIR || "/evidence";
await mkdir(out, { recursive: true });
const base = "http://127.0.0.1:5173";
const results = [];
for (const engine of ["chromium", "firefox", "webkit"]) {
  const browser = await engines[engine].launch();
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
    const errors = []; let requests = 0;
    page.on("pageerror", e => errors.push(e.message));
    await page.route("**/api/**", route => { requests++; return route.abort(); });
    await page.goto(base + "/settings");
    assert.equal(await page.locator("html").getAttribute("data-theme"), "midnight-steel");
    for (const theme of ["Midnight Steel", "Warm Obsidian"]) {
      await page.getByRole("button", { name: new RegExp(theme) }).click();
      for (const width of [1920, 1440, 1280, 1024, 768, 390, 360]) {
        await page.setViewportSize({ width, height: 1000 });
        await page.evaluate(() => document.fonts.ready);
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
        assert.equal(await page.locator(".appearance-option[aria-pressed=true]").count(), 1);
        if (engine === "chromium" && [1440, 390].includes(width)) await page.screenshot({ path: `${out}/appearance-${theme.replaceAll(" ", "-")}-${width}.png`, fullPage: true });
        results.push(`${engine} ${theme} Appearance ${width}`);
      }
      await page.reload();
      assert.equal(await page.getByRole("button", { name: new RegExp(theme) }).getAttribute("aria-pressed"), "true");
    }
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto(base + "/studio");
    await page.locator("#idea").fill("A grounded account of simplifying a deployment.");
    await page.getByRole("button", { name: "Write a draft manually" }).click();
    await page.locator("#draft").fill("My draft must survive a theme change.");
    await page.locator("#audience").fill("Engineers");
    await page.locator("#style").selectOption("Storytelling");
    await page.locator('input[type="file"]').setInputFiles({ name: "preview.png", mimeType: "image/png", buffer: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aZPkAAAAASUVORK5CYII=", "base64") });
    await page.locator('.quiet-dock .dock-link[href="/settings"]').click();
    await page.getByRole("button", { name: /Midnight Steel/ }).click();
    await page.locator('.quiet-dock .dock-link[aria-label="AI Studio"]').click();
    assert.equal(await page.locator("#draft").inputValue(), "My draft must survive a theme change.");
    assert.equal(await page.locator("#style").inputValue(), "Storytelling");
    assert.equal(await page.locator("#audience").inputValue(), "Engineers");
    assert.equal(await page.locator(".thumbnails img").count(), 1);
    for (const theme of ["midnight-steel", "warm-obsidian"]) {
      await page.evaluate(async theme => (await import("/src/lib/theme.js")).setTheme(theme), theme);
      if (engine === "chromium") await page.screenshot({ path: `${out}/studio-${theme}.png`, fullPage: true });
    }
    await page.evaluate(() => localStorage.setItem("postwave.theme", "invalid"));
    await page.reload();
    assert.equal(await page.locator("html").getAttribute("data-theme"), "midnight-steel");
    const restricted = await browser.newPage();
    await restricted.addInitScript(() => { Object.defineProperty(window, "localStorage", { get() { throw new DOMException("Blocked", "SecurityError"); } }); });
    await restricted.goto(base + "/settings");
    await restricted.getByRole("button", { name: /Warm Obsidian/ }).click();
    await restricted.getByRole("status").filter({ hasText: "Browser storage is unavailable" }).waitFor();
    assert.equal(await restricted.locator("html").getAttribute("data-theme"), "warm-obsidian");
    await restricted.close();
    assert.equal(requests, 0);
    assert.deepEqual(errors, []);
    results.push(`${engine} state, image, preference persistence, invalid preference, blocked storage, zero API requests`);

    let releaseRequest;
    const pendingRequest = new Promise(resolve => { releaseRequest = resolve; });
    await page.route("**/api/generate-post", route => releaseRequest(route));
    await page.locator("#idea").fill("A real engineering lesson about clearer deployment decisions.");
    await page.getByRole("button", { name: "Generate & compare" }).click();
    const pending = await pendingRequest;
    await page.locator('.quiet-dock .dock-link[href="/settings"]').click();
    await page.getByRole("button", { name: /Warm Obsidian/ }).click();
    const mockPost = "A mocked result that survives changing appearance during generation.";
    await pending.fulfill({ contentType: "application/json", body: JSON.stringify({ post: mockPost,
      candidates: [{ id: "mock-a", provider: "mock", model: "fixture", post: mockPost, review: null, overall_score: null }],
      selected_candidate_id: "mock-a", recommended_candidate_id: null, judge_status: "unavailable", judge_model: "fixture", warnings: [] }) });
    await page.locator('.quiet-dock .dock-link[aria-label="AI Studio"]').click();
    await page.waitForFunction(() => document.querySelector("#draft").value.startsWith("A mocked result"));
    results.push(`${engine} in-flight mocked generation survives Appearance navigation and theme switching`);

    if (engine === "chromium") {
      // Render the actual React component in a browser-only harness. No app route/file is added.
      await page.goto(base + "/settings");
      await page.evaluate(async () => {
        const source = await (await fetch("/src/main.jsx")).text();
        const reactUrl = source.match(/"([^"]+\/react\.js[^"]*)"/)[1];
        const domUrl = source.match(/"([^"]+\/react-dom_client\.js[^"]*)"/)[1];
        const React = (await import(reactUrl)).default;
        const renderer = await import(domUrl);
        const createRoot = renderer.createRoot || renderer.default.createRoot;
        const { default: Surface } = await import("/src/components/ui/EnergizedSurface.jsx");
        document.getElementById("root").style.display = "none";
        const host = document.createElement("div"); document.body.append(host);
        host.id = "material-harness";
        createRoot(host).render(React.createElement("div", { style: { padding: "32px" } }, ...["rectangle", "hexagon"].map(shape => React.createElement("div", { key: shape, id: shape, className: "energized-surface", "data-energy": "selected", style: { width: shape === "rectangle" ? 600 : 240, height: shape === "rectangle" ? 330 : 276, marginBottom: 32 } }, React.createElement(Surface, { shape })))));
      });
      await page.locator("#rectangle svg").waitFor();
      const prototype = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
      await prototype.goto("http://host.docker.internal:5180/signature/#materials");
      await prototype.addStyleTag({ content: ".rect-specimens .state-2{width:600px;height:330px}.hex-specimens .state-2{width:240px;height:276px}.material-card>span,.hex-content{visibility:hidden}.energy{transition:none!important}" });
      for (const theme of ["midnight-steel", "warm-obsidian"]) {
        await page.evaluate(async t => (await import("/src/lib/theme.js")).setTheme(t), theme);
        await prototype.evaluate(t => chooseTheme(t), theme);
        await prototype.mouse.move(0, 0);
        for (const [shape, selector] of [["rectangle", ".rect-specimens .state-2"], ["hexagon", ".hex-specimens .state-2"]]) {
          const actual = await page.locator(`#${shape}`).screenshot({ path: `${out}/integrated-${shape}-${theme}.png` });
          const approved = await prototype.locator(selector).screenshot({ path: `${out}/prototype-${shape}-${theme}.png` });
          const difference = await page.evaluate(async ([a, b]) => {
            async function pixels(data) { const img = new Image(); img.src = "data:image/png;base64," + data; await img.decode(); const canvas = document.createElement("canvas"); canvas.width = img.width; canvas.height = img.height; const ctx = canvas.getContext("2d"); ctx.drawImage(img, 0, 0); return ctx.getImageData(0, 0, img.width, img.height).data; }
            const x = await pixels(a), y = await pixels(b); let sum = 0; for (let i = 0; i < x.length; i++) sum += Math.abs(x[i] - y[i]); return sum / x.length;
          }, [actual.toString("base64"), approved.toString("base64")]);
          results.push(`${shape} ${theme}: mean absolute channel difference ${difference.toFixed(4)}/255`);
          assert(difference < 2, `Material differs from approved prototype: ${difference}`);
        }
      }
      await page.emulateMedia({ reducedMotion: "reduce" });
      assert.equal(await page.locator(".energized-light").first().evaluate(e => getComputedStyle(e).transitionDuration), "0s");
      await prototype.close();
    }
  } finally { await browser.close(); }
}
await writeFile(`${out}/results.json`, JSON.stringify(results, null, 2));
console.log(`PASS ${results.length} theme/material checks`);
