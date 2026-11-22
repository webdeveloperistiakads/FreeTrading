/**
 * Verifies the Freya AI open/close animation against a running production server, records a video, saves a screenshot
 * sequence into /screenshots/ai, and measures frame rate. Run from /frontend:
 *   NEXT_DIST_DIR=.next-check npx next build && NEXT_DIST_DIR=.next-check npx next start -p 3200
 *   node scripts/verify-ai-animation.mjs http://localhost:3200
 */
import fs from "node:fs";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3200";
const OUT = "screenshots/ai";
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36";
const results = [];
const check = (name, ok, detail = "") => {
  results.push({ name, ok });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  (" + detail + ")" : ""}`);
};
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const browser = await chromium.launch({ channel: "chrome" });

/** In-page sampler: records what is on screen every animation frame, so the sequence can be proven, not guessed. */
const SAMPLER = () => {
  window.__samples = [];
  window.__run = true;
  const t0 = performance.now();
  let last = t0;
  const tick = (now) => {
    const dlg = document.querySelector('[role="dialog"]');
    const launcher = document.querySelector('button[aria-label^="Open"]')?.parentElement;
    const canvas = document.querySelector("canvas");
    const backdrop = document.querySelector('div[aria-hidden="true"].backdrop-blur-\\[6px\\]');
    const fly = [...document.body.children].find((e) => e.style.zIndex === "95" && e.querySelector("img"));
    window.__samples.push({
      t: Math.round(now - t0),
      dt: now - last,
      fly: !!fly,
      canvas: !!canvas,
      canvasOpacity: canvas ? Number(getComputedStyle(canvas).opacity) : 0,
      dialogLeft: dlg ? parseFloat(dlg.style.left) : null,
      dialogX: dlg ? new DOMMatrixReadOnly(getComputedStyle(dlg).transform).m41 : 0,
      dialogActive: dlg?.getAttribute("aria-hidden") === "false",
      launcherOpacity: launcher ? Number(getComputedStyle(launcher).opacity) : null,
      launcherScale: launcher ? new DOMMatrixReadOnly(getComputedStyle(launcher).transform).a : null,
      backdrop: backdrop ? Number(getComputedStyle(backdrop).opacity) : 0,
    });
    last = now;
    if (window.__run) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};
const stopSampler = (page) => page.evaluate(() => { window.__run = false; return window.__samples; });
const firstTime = (s, pred) => s.find(pred)?.t ?? null;

async function newPage(opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, userAgent: UA, ...opts });
  await ctx.addInitScript(() => localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })));
  const page = await ctx.newPage();
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
await page.waitForFunction(() => !document.documentElement.hasAttribute("data-truck"), null, { timeout: 8000 }).catch(() => {}); // the home-page truck splash plays on a first visit
  await page.waitForSelector('button[aria-label="Open Freya AI"]', { timeout: 15000 });
  await wait(500);
  return { ctx, page };
}

/** Takes screenshots as fast as possible until `done()` is true (max 3s). Returns the file names. */
async function burst(page, prefix, done) {
  const files = [];
  const t0 = Date.now();
  let i = 0;
  while (Date.now() - t0 < 3000) {
    const name = `${prefix}-${String(i++).padStart(2, "0")}-${String(Date.now() - t0).padStart(4, "0")}ms.jpg`;
    await page.screenshot({ path: `${OUT}/${name}`, type: "jpeg", quality: 60 });
    files.push(name);
    if (await done()) break;
  }
  return files;
}

const dialogOpen = (page) => page.evaluate(() => document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "false");
const launcherBack = (page) => page.evaluate(() => { const b = document.querySelector('button[aria-label^="Open"]'); return !!b && Number(getComputedStyle(b.parentElement).opacity) > 0.95 && document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "true"; });

/* ================================================================== main run, with video */
const mainCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, userAgent: UA, recordVideo: { dir: OUT, size: { width: 1440, height: 900 } } });
await mainCtx.addInitScript(() => localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })));
const page = await mainCtx.newPage();
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await page.waitForFunction(() => !document.documentElement.hasAttribute("data-truck"), null, { timeout: 8000 }).catch(() => {}); // the home-page truck splash plays on a first visit
await page.waitForSelector('button[aria-label="Open Freya AI"]', { timeout: 15000 });
await wait(600);

// idle state: launcher only, no stray white circle
await page.screenshot({ path: `${OUT}/00-idle.png` });
const idleInfo = await page.evaluate(() => {
  const near = document.elementsFromPoint(window.innerWidth - 44, window.innerHeight - 44);
  const buttons = [...document.querySelectorAll("button")].filter((b) => { const r = b.getBoundingClientRect(); return r.right > window.innerWidth - 120 && r.bottom > window.innerHeight - 120 && r.width > 0; });
  return { corner: near.slice(0, 3).map((e) => e.tagName + ":" + (e.getAttribute("aria-label") ?? "")), buttons: buttons.map((b) => b.getAttribute("aria-label")) };
});
check("Idle: exactly one button in the bottom-right corner (the FT launcher)", idleInfo.buttons.length === 1 && idleInfo.buttons[0] === "Open Freya AI", JSON.stringify(idleInfo.buttons));

// hover = preload three.js
const jsBefore = await page.evaluate(() => performance.getEntriesByType("resource").filter((e) => /\.js/.test(e.name)).map((e) => e.name));
await page.hover('button[aria-label="Open Freya AI"]');
await wait(2500);
const lazy = await page.evaluate((known) => performance.getEntriesByType("resource").filter((e) => /\.js/.test(e.name) && !known.includes(e.name)).map((e) => ({ n: e.name.split("/").pop(), kb: Math.round(e.encodedBodySize / 1024) })), jsBefore);
const bigLazy = lazy.filter((x) => x.kb > 100);
check("three.js (a large separate chunk) downloads on hover, before the click", bigLazy.length >= 1, lazy.map((x) => x.n.slice(0, 18) + " " + x.kb + "KB").join(", "));
check("The paper scene and snapshot are primed on hover (WebGL canvas exists, invisible)", await page.evaluate(() => { const c = document.querySelector("canvas"); return !!c && getComputedStyle(c).opacity === "0"; }));

// ---------------------------------------------------------------- OPEN
await page.evaluate(SAMPLER);
const openStart = Date.now();
await page.click('button[aria-label="Open Freya AI"]');
const openFrames = await burst(page, "open", () => dialogOpen(page));
const openSettled = Date.now() - openStart;
await wait(400);
const openSamples = await stopSampler(page);

const tFly = firstTime(openSamples, (s) => s.fly);
const tFlyEnd = openSamples.filter((s) => s.fly).at(-1)?.t ?? null;
const tCanvas = firstTime(openSamples, (s) => s.canvas && s.canvasOpacity > 0.9);
const tOpen = firstTime(openSamples, (s) => s.dialogActive);
const minLauncherScale = Math.min(...openSamples.filter((s) => s.launcherScale && s.t < (tFly ?? 200) + 10).map((s) => s.launcherScale));
console.log(`   timeline: fly ${tFly}-${tFlyEnd}ms | paper canvas visible from ${tCanvas}ms | real modal open at ${tOpen}ms | launcher squash min scale ${minLauncherScale.toFixed(2)}`);
check("Open: the icon is fired out of the launcher (flying copy exists)", tFly !== null);
check("Open: the flight lasts about 350ms", tFlyEnd !== null && tFly !== null && tFlyEnd - tFly >= 250 && tFlyEnd - tFly <= 520, `${(tFlyEnd ?? 0) - (tFly ?? 0)}ms`);
check("Open: the launcher squashes to about 0.9 first", minLauncherScale <= 0.93, minLauncherScale.toFixed(2));
check("Open: the paper (three.js canvas) takes over at the centre after the flight", tCanvas !== null && tFlyEnd !== null && tCanvas >= tFlyEnd - 60);
check("Open: the real modal is swapped in after the paper unfold (~0.45s)", tOpen !== null && tCanvas !== null && tOpen - tCanvas >= 300 && tOpen - tCanvas <= 800, `${(tOpen ?? 0) - (tCanvas ?? 0)}ms`);
check("Open: whole sequence is about one second", tOpen !== null && tOpen >= 700 && tOpen <= 1700, `${tOpen}ms to open`);
check("Open: the backdrop dims the page", Math.max(...openSamples.map((s) => s.backdrop)) > 0.95);
check("Open: the launcher hides while the chat is open", (await page.evaluate(() => Number(getComputedStyle(document.querySelector('button[aria-label^="Open"]').parentElement).opacity))) < 0.05);

const dlg = await page.evaluate(() => { const d = document.querySelector('[role="dialog"]'); const r = d.getBoundingClientRect(); return { left: r.left, top: r.top, w: r.width, h: r.height, radius: getComputedStyle(d).borderTopLeftRadius, aria: d.getAttribute("aria-modal"), role: d.getAttribute("role") }; });
check("Modal is 440x660, centred, radius 24", Math.round(dlg.w) === 440 && Math.round(dlg.h) === 660 && Math.abs(dlg.left + dlg.w / 2 - 720) <= 1 && Math.abs(dlg.top + dlg.h / 2 - 450) <= 1 && dlg.radius === "24px", `${dlg.w}x${dlg.h} at ${dlg.left},${dlg.top}`);
check('role="dialog" and aria-modal="true"', dlg.role === "dialog" && dlg.aria === "true");
check("Message input has focus after opening", await page.evaluate(() => document.activeElement?.getAttribute("aria-label") === "Message"));
check("Page scroll is locked while open", (await page.evaluate(() => getComputedStyle(document.documentElement).overflow)) === "hidden");
await page.screenshot({ path: `${OUT}/20-open.png` });

// header
const header = await page.evaluate(() => {
  const d = document.querySelector('[role="dialog"]');
  const status = [...d.querySelectorAll("span")].find((s) => s.textContent === "Online · Shopping assistant");
  const nameRow = [...d.querySelectorAll("div")].find((x) => x.textContent?.startsWith("Freya AI") && x.children.length === 2 && x.className.includes("whitespace-nowrap"));
  const labels = [...d.querySelectorAll("header button")].map((b) => b.getAttribute("aria-label")).filter(Boolean);
  const closeBtn = d.querySelector("[data-ai-close]");
  const cr = closeBtn.getBoundingClientRect();
  const texts = [...d.querySelectorAll("header button")].map((b) => { const c = b.cloneNode(true); c.querySelectorAll('[role="tooltip"]').forEach((t) => t.remove()); return c.textContent?.trim(); }).filter(Boolean);
  return { statusH: status.getBoundingClientRect().height, nameH: nameRow?.getBoundingClientRect().height ?? 0, labels, closeSize: [cr.width, cr.height], iconButtonTexts: texts, beta: !!d.textContent.includes("BETA") };
});
check("Header: status and name stay on one line each (no wrapping)", header.statusH < 20 && header.nameH < 28, `status ${Math.round(header.statusH)}px, name ${Math.round(header.nameH)}px`);
check("Header: icon buttons for Customise and New chat (no text buttons)", header.labels.includes("Customise") && header.labels.includes("New chat") && !header.iconButtonTexts.some((t) => t === "Customise" || t === "New"), JSON.stringify(header.labels) + " visible text: " + JSON.stringify(header.iconButtonTexts));
check("Header: clearly visible X close button", header.labels.includes("Close chat") && header.closeSize[0] >= 32);
await page.hover('[aria-label="Customise"]');
await wait(250);
check("Header: tooltip shows on hover", (await page.evaluate(() => Number(getComputedStyle(document.querySelector('[role="dialog"] [role="tooltip"]')).opacity))) > 0.9);
await page.mouse.move(700, 120);

// focus trap
for (let i = 0; i < 24; i++) await page.keyboard.press("Tab");
check("Focus is trapped inside the dialog (24 Tab presses)", await page.evaluate(() => document.querySelector('[role="dialog"]').contains(document.activeElement)));

// backdrop click does NOT close, only nudges
await page.evaluate(SAMPLER);
await page.mouse.click(60, 60);
await wait(600);
const nudge = await stopSampler(page);
check("Clicking the dark backdrop does NOT close the chat", await dialogOpen(page));
check("Backdrop click nudges the modal left and right", Math.max(...nudge.map((s) => Math.abs(s.dialogX))) >= 2.5, `max shift ${Math.max(...nudge.map((s) => Math.abs(s.dialogX))).toFixed(1)}px`);

// ---------------------------------------------------------------- CLOSE via X
await page.evaluate(SAMPLER);
await page.click("[data-ai-close]");
const closeFrames = await burst(page, "close", () => launcherBack(page));
await wait(400);
const closeSamples = await stopSampler(page);
const cCanvas = firstTime(closeSamples, (s) => s.canvas);
const cEnd = firstTime(closeSamples, (s) => s.launcherOpacity !== null && s.launcherOpacity > 0.95 && !s.canvas);
console.log(`   timeline: paper canvas from ${cCanvas}ms | launcher back at ${cEnd}ms`);
check("Close (X): crumple (0.12s fade + 0.4s) then ball flight (0.3s) back to the launcher", cCanvas !== null && cEnd !== null && cEnd - cCanvas >= 650 && cEnd - cCanvas <= 1300, `${(cEnd ?? 0) - (cCanvas ?? 0)}ms on the paper canvas`);
check("Close: crumple starts right after the click (snapshot was already fresh)", cCanvas !== null && cCanvas <= 400, `${cCanvas}ms after the click`);
check("Close: the launcher is visible again and the dialog is hidden", await launcherBack(page));
check("Close: page scroll is unlocked", (await page.evaluate(() => getComputedStyle(document.documentElement).overflow)) !== "hidden");
check("Close: focus returns to the launcher", await page.evaluate(() => document.activeElement?.getAttribute("aria-label") === "Open Freya AI"));
check("Close: no stray flying elements or canvases left behind", await page.evaluate(() => !document.querySelector("canvas") && ![...document.body.children].some((e) => e.style.zIndex === "95" || e.style.zIndex === "94")));
await page.screenshot({ path: `${OUT}/40-closed.png` });

// ---------------------------------------------------------------- Esc works too
await page.click('button[aria-label="Open Freya AI"]');
await page.waitForFunction(() => document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "false", null, { timeout: 5000 });
await wait(300);
await page.keyboard.press("Escape");
await page.waitForFunction(() => { const b = document.querySelector('button[aria-label^="Open"]'); return !!b && Number(getComputedStyle(b.parentElement).opacity) > 0.95 && !document.querySelector("canvas") && document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "true"; }, null, { timeout: 6000 });
check("Esc also closes the chat (keyboard users)", true);
await wait(700);

// ---------------------------------------------------------------- frame rate of the open animation (second, warm open)
await page.evaluate(SAMPLER);
await page.click('button[aria-label="Open Freya AI"]');
await page.waitForFunction(() => document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "false", null, { timeout: 5000 });
await wait(300);
const warm = await stopSampler(page);
const anim = warm.filter((s) => s.t > 40 && s.t < (firstTime(warm, (x) => x.dialogActive) ?? 1200));
const fps = anim.length / (((anim.at(-1)?.t ?? 1) - (anim[0]?.t ?? 0)) / 1000);
const worst = Math.max(...anim.map((s) => s.dt));
const slow = anim.filter((s) => s.dt > 25).length;
check("Open animation runs at 55+ fps", fps >= 55, `${fps.toFixed(0)} fps average, slowest frame ${worst.toFixed(0)}ms, ${slow} frames over 25ms of ${anim.length}`);
await page.keyboard.press("Escape");
await wait(1200);
// A Chrome trace of one more warm open: load screenshots/ai/ai-open-trace.json in DevTools > Performance > Load profile.
await browser.startTracing(page, { path: `${OUT}/ai-open-trace.json`, categories: ["devtools.timeline", "disabled-by-default-devtools.timeline", "blink.user_timing", "gpu"] });
await page.click('button[aria-label="Open Freya AI"]');
await page.waitForFunction(() => document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "false", null, { timeout: 5000 });
await wait(400);
await browser.stopTracing();
await page.keyboard.press("Escape");
await wait(1200);
await mainCtx.close();
const video = fs.readdirSync(OUT).find((n) => n.endsWith(".webm"));
if (video) fs.renameSync(`${OUT}/${video}`, `${OUT}/ai-open-close-recording.webm`);

/* ================================================================== reduced motion */
{
  const { ctx, page: p } = await newPage({ reducedMotion: "reduce" });
  await p.evaluate(SAMPLER);
  await p.click('button[aria-label="Open Freya AI"]');
  await p.waitForFunction(() => document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "false", null, { timeout: 5000 });
  await wait(300);
  const s = await stopSampler(p);
  check("Reduced motion: no flying icon and no paper canvas", !s.some((x) => x.fly) && !s.some((x) => x.canvas));
  const tOpenR = firstTime(s, (x) => x.dialogActive);
  check("Reduced motion: opens with a quick fade (~150ms)", tOpenR !== null && tOpenR <= 450, `${tOpenR}ms`);
  await p.screenshot({ path: `${OUT}/50-reduced-motion-open.png` });
  await p.evaluate(SAMPLER);
  await p.click("[data-ai-close]");
  await p.waitForFunction(() => { const b = document.querySelector('button[aria-label^="Open"]'); return !!b && Number(getComputedStyle(b.parentElement).opacity) > 0.95 && !document.querySelector("canvas") && document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "true"; }, null, { timeout: 6000 });
  await wait(300);
  const c = await stopSampler(p);
  check("Reduced motion: closes with a quick fade, no crumple", !c.some((x) => x.canvas) && (await launcherBack(p)));
  await ctx.close();
}

/* ================================================================== mobile (full screen, 25% faster) */
{
  const { ctx, page: p } = await newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await p.evaluate(SAMPLER);
  await p.tap('button[aria-label="Open Freya AI"]');
  await p.waitForFunction(() => document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "false", null, { timeout: 6000 });
  await wait(300);
  const s = await stopSampler(p);
  const r = await p.evaluate(() => { const b = document.querySelector('[role="dialog"]').getBoundingClientRect(); return { w: b.width, h: b.height, l: b.left, t: b.top, radius: getComputedStyle(document.querySelector('[role="dialog"]')).borderTopLeftRadius }; });
  check("Mobile: the modal is full screen with square corners", Math.round(r.w) === 390 && Math.round(r.h) === 844 && r.l === 0 && r.t === 0 && r.radius === "0px", JSON.stringify(r));
  const tM = firstTime(s, (x) => x.dialogActive);
  check("Mobile: animation is faster than desktop", tM !== null && tM < 1250, `${tM}ms to open`);
  await p.screenshot({ path: `${OUT}/60-mobile-open.png` });
  await ctx.close();
}

/* ================================================================== no WebGL: CSS fallback */
{
  const { ctx, page: p } = await (async () => {
    const c = await browser.newContext({ viewport: { width: 1440, height: 900 }, userAgent: UA });
    await c.addInitScript(() => {
      localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 }));
      const orig = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type, ...rest) { return /webgl/i.test(type) ? null : orig.call(this, type, ...rest); };
    });
    const pg = await c.newPage();
    await pg.goto(BASE + "/", { waitUntil: "networkidle" });
    await pg.waitForSelector('button[aria-label="Open Freya AI"]', { timeout: 15000 });
    await wait(500);
    return { ctx: c, page: pg };
  })();
  await p.evaluate(SAMPLER);
  await p.click('button[aria-label="Open Freya AI"]');
  await p.waitForFunction(() => document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "false", null, { timeout: 6000 });
  await wait(300);
  const s = await stopSampler(p);
  check("No WebGL: the CSS fallback opens the chat (flight, then unfold) without a canvas", s.some((x) => x.fly) && !s.some((x) => x.canvas) && (await dialogOpen(p)));
  await p.screenshot({ path: `${OUT}/70-fallback-open.png` });
  await p.click("[data-ai-close]");
  await p.waitForFunction(() => { const b = document.querySelector('button[aria-label^="Open"]'); return !!b && Number(getComputedStyle(b.parentElement).opacity) > 0.95 && !document.querySelector("canvas") && document.querySelector('[role="dialog"]')?.getAttribute("aria-hidden") === "true"; }, null, { timeout: 8000 });
  check("No WebGL: the CSS fallback closes cleanly", await launcherBack(p));
  await ctx.close();
}

await browser.close();
console.log(`\nframes captured: ${openFrames.length} (open) + ${closeFrames.length} (close); settled in ${openSettled}ms`);
const failed = results.filter((x) => !x.ok);
console.log(`${results.length - failed.length}/${results.length} checks passed`);
process.exit(failed.length ? 1 : 0);
