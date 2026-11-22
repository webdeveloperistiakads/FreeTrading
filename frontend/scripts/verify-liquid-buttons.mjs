/**
 * Verifies the water-filling button against a running production server: fill/colour per button, ripple + press,
 * keyboard focus, disabled, reduced motion, touch, CLS, fps. Saves mid-fill screenshots to /screenshots/buttons.
 *   NEXT_DIST_DIR=.next-check npx next start -p 3200 ; node scripts/verify-liquid-buttons.mjs http://localhost:3200
 */
import fs from "node:fs";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3200";
const OUT = "screenshots/buttons";
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  (" + detail + ")" : ""}`);
};
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await chromium.launch({ channel: "chrome" });

/** transform translateY / scale of the water layer, and label colour */
const state = (el) => {
  const liquid = el.querySelector(":scope > .liquid-clip > .liquid");
  const m = new DOMMatrixReadOnly(getComputedStyle(liquid).transform);
  const h = el.getBoundingClientRect().height;
  return { lw: el.offsetWidth, lh: el.offsetHeight, ty: m.m42, scale: m.a, h, color: getComputedStyle(el).color, water: getComputedStyle(liquid).color, wave: getComputedStyle(el.querySelector(".wave")).animationPlayState, opacity: getComputedStyle(liquid).opacity };
};
const rgb = (c) => c.match(/[\d.]+/g).slice(0, 3).map((n) => Math.round(Number(n))).join(",");

const targets = [
  { name: "Search", path: "/", sel: 'button[type="submit"].liquid-btn', fill: "21,24,29", text: "255,255,255", shot: "search" },
  { name: "Cart", path: "/", sel: "[data-cart-button]", fill: "248,107,27", text: "255,255,255", shot: "cart" },
  { name: "Track your order", path: "/", sel: 'a.liquid-btn:has-text("Track your order")', fill: "21,24,29", text: "255,255,255", shot: "track", hero: true },
  { name: "Returns & refunds", path: "/", sel: 'a.liquid-btn:has-text("Returns")', fill: "255,255,255", text: "21,24,29", shot: "returns", hero: true },
  { name: "Up to 40% off pill", path: "/", sel: 'span.liquid-btn:has-text("limited stock")', fill: "255,255,255", text: "248,107,27", shot: "flash-pill" },
  { name: "Open your store", path: "/", sel: 'span.liquid-btn:has-text("Open your store")', fill: "21,24,29", text: "255,255,255", shot: "open-store", altText: "Open" },
  { name: "Wishlist heart", path: "/", sel: 'button[aria-label="Add to wishlist"]', fill: "248,107,27", text: "255,255,255", shot: "heart", icon: true },
  { name: "Carousel next arrow", path: "/", sel: 'button[aria-label="Next slide"]', fill: "248,107,27", text: "255,255,255", shot: "arrow", icon: true },
];

const ctx = await browser.newContext({ viewport: { width: 1360, height: 900 } });
const page = await ctx.newPage();
await page.addInitScript(() => {
  window.__cls = 0;
  new PerformanceObserver((l) => l.getEntries().forEach((e) => !e.hadRecentInput && (window.__cls += e.value))).observe({ type: "layout-shift", buffered: true });
});
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));

let current = "";
for (const t of targets) {
  if (t.path !== current) {
    await page.goto(BASE + t.path, { waitUntil: "networkidle" });
    await wait(1200);
    current = t.path;
  }
  let loc = page.locator(t.sel).first();
  if (t.hero) {
    loc = page.locator(t.sel).filter({ visible: true }).first();
    for (let k = 0; k < 8 && (await page.locator(t.sel).filter({ visible: true }).count()) === 0; k++) {
      await page.locator('button[aria-label="Next slide"]').click();
      await wait(700);
    }
    loc = page.locator(t.sel).filter({ visible: true }).first();
  }
  if ((await loc.count()) === 0) {
    check(`${t.name}: found`, !!t.optional, "not on page" + (t.optional ? " (optional)" : ""));
    continue;
  }
  await loc.scrollIntoViewIfNeeded();
  await page.mouse.move(2, 2);
  await wait(500);
  const box = await loc.boundingBox();
  const rest = await loc.evaluate(state);
  await loc.hover();
  await wait(70); // mid-fill (the curve is strongly ease-out, so it is ~done by 200ms)
  await page.screenshot({ path: `${OUT}/${t.shot}-mid.png`, clip: { x: Math.max(0, box.x - 20), y: Math.max(0, box.y - 20), width: Math.min(box.width + 40, 400), height: box.height + 40 } });
  const mid = await loc.evaluate(state);
  await wait(600);
  const full = await loc.evaluate(state);
  const box2 = await loc.boundingBox();
  const lay = (await loc.evaluate((el) => [el.offsetWidth, el.offsetHeight]));
  const same = lay[0] === rest.lw && lay[1] === rest.lh;
  const filled = t.icon ? full.scale > 1 : full.ty < full.h * 0.2;
  const resting = t.icon ? rest.scale < 0.05 : rest.ty > rest.h * 0.9;
  const midway = t.icon ? mid.scale > 0.05 && mid.scale < 1.12 : mid.ty > full.ty + 1 && mid.ty < rest.ty - 1;
  check(`${t.name}: hidden at rest, rising mid-fill, filled after`, resting && filled && midway, `ty ${rest.ty.toFixed(0)}→${mid.ty.toFixed(0)}→${full.ty.toFixed(0)} scale ${rest.scale.toFixed(2)}→${mid.scale.toFixed(2)}→${full.scale.toFixed(2)}`);
  check(`${t.name}: water ${t.fill}, label ${t.text} when filled`, rgb(full.water) === t.fill && rgb(full.color) === t.text, `water ${rgb(full.water)} text ${rgb(full.color)}`);
  check(`${t.name}: wave moving while hovered`, full.wave === "running");
  check(`${t.name}: no size change`, same, `layout ${rest.lw}x${rest.lh} → ${lay[0]}x${lay[1]}`);
  await page.mouse.move(2, 2);
  await wait(120);
  const drain = await loc.evaluate(state);
  check(`${t.name}: wave still moving while draining`, drain.wave === "running");
  await wait(700);
  const back = await loc.evaluate(state);
  check(`${t.name}: drained after leave`, t.icon ? back.scale < 0.05 : back.ty > back.h * 0.9);
}

/* ---- click ripple from the exact point, and the 0.97 press ---- */
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await wait(800);
const cart = page.locator("[data-cart-button]");
const cb = await cart.boundingBox();
await page.mouse.move(cb.x + 10, cb.y + 10);
await page.mouse.down();
await wait(60);
const rip = await cart.evaluate((el) => {
  const d = el.querySelector(".ripple-drop");
  const b = el.getBoundingClientRect();
  const r = d?.getBoundingClientRect();
  return { has: !!d, cx: r ? r.left + r.width / 2 - b.left : null, cy: r ? r.top + r.height / 2 - b.top : null, tf: getComputedStyle(el).transform };
});
await wait(120);
const pressed = await cart.evaluate((el) => new DOMMatrixReadOnly(getComputedStyle(el).transform).a);
await page.mouse.move(2, 2);
await page.mouse.up();
check("Click: ripple starts at the click point", rip.has && Math.abs(rip.cx - 10) < 25 && Math.abs(rip.cy - 10) < 25, `centre ${rip.cx?.toFixed(0)},${rip.cy?.toFixed(0)} expected ~10,10`);
check("Click: button presses to 0.97", Math.abs(pressed - 0.97) < 0.01, `scale ${pressed.toFixed(3)}`);
await wait(700);
check("Click: ripple removed after 500ms", (await cart.evaluate((el) => el.querySelectorAll(".ripple-drop").length)) === 0);

/* ---- keyboard focus shows the same fill ---- */
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await wait(800);
let focusedFilled = null;
for (let i = 0; i < 25 && !focusedFilled; i++) {
  await page.keyboard.press("Tab");
  await wait(60);
  const r = await page.evaluate(() => {
    const el = document.activeElement;
    if (!el?.classList.contains("liquid-btn") || !el.matches(":focus-visible")) return null;
    return { label: (el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 24) };
  });
  if (r) {
    await wait(600);
    const s = await page.evaluate(() => {
      const el = document.activeElement;
      const lq = el.querySelector(":scope > .liquid-clip > .liquid");
      return { ty: new DOMMatrixReadOnly(getComputedStyle(lq).transform).m42, h: el.getBoundingClientRect().height, sc: new DOMMatrixReadOnly(getComputedStyle(lq).transform).a, icon: el.dataset.variant === "icon" };
    });
    focusedFilled = { ...r, ...s };
  }
}
check("Keyboard Tab: focused button shows the same fill", !!focusedFilled && (focusedFilled.icon ? focusedFilled.sc > 1 : focusedFilled.ty < focusedFilled.h * 0.2), JSON.stringify(focusedFilled));

/* ---- disabled: no water, no ripple, not-allowed ---- */
await page.goto(BASE + "/p/" + (await page.locator('a[href^="/p/"]').first().getAttribute("href")).split("/p/")[1], { waitUntil: "networkidle" });
await wait(800);
const dis = page.locator('button[aria-label="Decrease quantity"]').first();
if (await dis.count()) {
  const dbox = await dis.boundingBox();
  await dis.hover({ force: true });
  await page.mouse.down();
  await wait(150);
  const d = await dis.evaluate((el) => ({ disabled: el.disabled, cursor: getComputedStyle(el).cursor, ty: new DOMMatrixReadOnly(getComputedStyle(el.querySelector(".liquid")).transform).m42, h: el.getBoundingClientRect().height, ripples: el.querySelectorAll(".ripple-drop").length }));
  await page.mouse.up();
  check("Disabled: no water, no ripple, cursor not-allowed", d.disabled && d.cursor === "not-allowed" && d.ty > d.h * 0.9 && d.ripples === 0, JSON.stringify(d));
} else check("Disabled: found a disabled button", false);

/* product-card Add to cart (product page) */
const add = page.locator('.liquid-btn:has-text("Add to cart")').first();
if (await add.count()) {
  await add.scrollIntoViewIfNeeded();
  await page.mouse.move(2, 2);
  await wait(400);
  const ab = await add.boundingBox();
  await add.hover();
  await wait(200);
  await page.screenshot({ path: `${OUT}/add-to-cart-mid.png`, clip: { x: Math.max(0, ab.x - 20), y: Math.max(0, ab.y - 20), width: Math.min(ab.width + 40, 400), height: ab.height + 40 } });
  await wait(600);
  const s = await add.evaluate(state);
  check("Add to cart (product page, outline): orange water, white text", rgb(s.water) === "248,107,27" && rgb(s.color) === "255,255,255" && s.ty < s.h * 0.2, `water ${rgb(s.water)} text ${rgb(s.color)} ty ${s.ty.toFixed(0)}`);
}

/* ---- CLS + fps while hovering across many buttons ---- */
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await wait(1500);
await page.evaluate(() => {
  window.__cls = 0;
  window.__f = [];
  let last = performance.now();
  window.__go = true;
  const tick = (n) => { window.__f.push(n - last); last = n; if (window.__go) requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
});
const hoverList = page.locator(".liquid-btn:visible");
const n = Math.min(await hoverList.count(), 14);
for (let i = 0; i < n; i++) {
  const el = hoverList.nth(i);
  if (!(await el.isVisible())) continue;
  const bb = await el.boundingBox();
  if (!bb || bb.y > 880 || bb.y < 0) continue;
  await page.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2, { steps: 4 });
  await wait(600);
}
await page.mouse.move(2, 2);
await wait(500);
const perf = await page.evaluate(() => {
  window.__go = false;
  const f = window.__f.slice(5);
  const sorted = [...f].sort((a, b) => a - b);
  return { cls: window.__cls, avgFps: 1000 / (f.reduce((a, b) => a + b, 0) / f.length), p95: sorted[Math.floor(sorted.length * 0.95)], worst: sorted.at(-1), frames: f.length, over25: f.filter((x) => x > 25).length };
});
check("CLS stays 0 while hovering", perf.cls === 0, `CLS ${perf.cls}`);
check("About 60fps while hovering", perf.avgFps > 55 && perf.p95 < 20, `avg ${perf.avgFps.toFixed(1)}fps, p95 frame ${perf.p95.toFixed(1)}ms, worst ${perf.worst.toFixed(1)}ms, ${perf.over25}/${perf.frames} frames over 25ms`);
check("No console or page errors", errors.length === 0, errors.slice(0, 2).join(" | "));
await ctx.close();

/* ---- reduced motion: plain cross-fade, no wave, no ripple ---- */
const rctx = await browser.newContext({ viewport: { width: 1360, height: 900 }, reducedMotion: "reduce" });
const rp = await rctx.newPage();
await rp.goto(BASE + "/", { waitUntil: "networkidle" });
await wait(1000);
const rc = rp.locator("[data-cart-button]");
const rb = await rc.boundingBox();
await rc.hover();
await wait(60);
const early = await rc.evaluate((el) => getComputedStyle(el.querySelector(".liquid")).opacity);
await wait(300);
const rm = await rc.evaluate((el) => {
  const lq = el.querySelector(".liquid");
  return { op: getComputedStyle(lq).opacity, tf: getComputedStyle(lq).transform, anim: getComputedStyle(el.querySelector(".wave")).animationName, dur: getComputedStyle(el).transitionDuration, color: getComputedStyle(el).color };
});
await rp.mouse.down();
await wait(80);
const rrip = await rc.evaluate((el) => el.querySelectorAll(".ripple-drop").length);
await rp.mouse.move(2, 2);
await rp.mouse.up();
check("Reduced motion: simple fade (opacity, no movement)", Number(rm.op) === 1 && (rm.tf === "none" || rm.tf === "matrix(1, 0, 0, 1, 0, 0)") && Number(early) < 1, `opacity ${early}→${rm.op}, transform ${rm.tf}`);
check("Reduced motion: no wave, no ripple, 150ms fade", rm.anim === "none" && rrip === 0 && rm.dur.includes("0.15s"), `wave anim ${rm.anim}, ripples ${rrip}, transition ${rm.dur}`);
await rctx.close();

/* ---- touch: tap fills, ripple, drains ---- */
const tctx = await browser.newContext({ viewport: { width: 400, height: 800 }, hasTouch: true, isMobile: true });
const tp = await tctx.newPage();
await tp.goto(BASE + "/", { waitUntil: "networkidle" });
await wait(1000);
const tc = tp.locator("[data-cart-button]");
await tc.tap();
await wait(350);
const tfill = await tc.evaluate((el) => ({ hover: el.hasAttribute("data-hover"), ty: new DOMMatrixReadOnly(getComputedStyle(el.querySelector(".liquid")).transform).m42, h: el.getBoundingClientRect().height }));
await wait(1500);
const tdrain = await tc.evaluate((el) => ({ hover: el.hasAttribute("data-hover"), ty: new DOMMatrixReadOnly(getComputedStyle(el.querySelector(".liquid")).transform).m42, h: el.getBoundingClientRect().height }));
check("Touch: tap fills, then drains", tfill.hover && tfill.ty < tfill.h * 0.3 && !tdrain.hover && tdrain.ty > tdrain.h * 0.9, `filled ty ${tfill.ty.toFixed(0)}, later ${tdrain.ty.toFixed(0)}`);
await tctx.close();
await browser.close();

const failed = results.filter((x) => !x).length;
console.log(`\n${results.length - failed}/${results.length} checks passed`);
process.exit(failed ? 1 : 0);
