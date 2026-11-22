/**
 * Verifies the /cart page and its loading animation against a production server. Saves screenshots to /screenshots/cart.
 *   NEXT_DIST_DIR=.next-check npx next start -p 3200 ; node scripts/verify-cart.mjs http://localhost:3200
 */
import fs from "node:fs";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3200";
const OUT = "screenshots/cart";
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const results = [];
const check = (name, ok, detail = "") => {
  results.push(ok);
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  (" + detail + ")" : ""}`);
};
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await chromium.launch({ channel: "chrome" });
const errors = [];
const watch = (page) => {
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text().slice(0, 160)));
};

/** In-page: when does the cart scene appear and disappear? */
const TIMER = () => {
  window.__scene = { first: null, last: null, mode: null, t0: null };
  const tick = (now) => {
    const el = document.querySelector("[data-cart-scene]");
    const s = window.__scene;
    if (el && el.closest("[data-cart-exit]") === null) {
      if (s.first === null) {
        s.first = now;
        s.mode = el.getAttribute("data-cart-scene");
      }
      s.last = now;
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};

/** Take a sequence of screenshots of the scene while it plays. */
async function sequence(page, name, maxMs = 3000, gap = 0) {
  const shots = [];
  const t0 = Date.now();
  let i = 0;
  while (Date.now() - t0 < maxMs) {
    const el = await page.$("[data-cart-scene]");
    if (!el) {
      if (shots.length) break;
      await wait(20);
      continue;
    }
    const box = await el.boundingBox();
    if (box) {
      const file = `${OUT}/${name}-${String(i).padStart(2, "0")}-${Date.now() - t0}ms.png`;
      await page.screenshot({ path: file, clip: { x: Math.max(0, box.x), y: box.y - 4, width: Math.min(box.width, 560), height: box.height + 8 } }).catch(() => {});
      shots.push(file);
      i++;
    }
    if (gap) await wait(gap);
  }
  return shots;
}

async function contactSheet(files, out, cols = 4) {
  if (!files.length) return;
  const b = await chromium.launch({ channel: "chrome" });
  const p = await b.newPage({ viewport: { width: 1200, height: 400 } });
  const html = `<body style="margin:0;background:#f4f4f4;display:grid;grid-template-columns:repeat(${cols},1fr);gap:6px;padding:6px;font:11px sans-serif">${files
    .map((f) => `<div><div>${f.split("/").pop()}</div><img style="width:100%;background:#fff" src="data:image/png;base64,${fs.readFileSync(f).toString("base64")}"></div>`)
    .join("")}</body>`;
  await p.setContent(html);
  await p.screenshot({ path: out, fullPage: true });
  await b.close();
}

/* ------------------------------------------------------------------ add to cart (toast) */
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await ctx.newPage();
watch(page);
const slugs = ["wireless-earbuds-active-noise-cancelling", "neckband-earphones", "power-bank-20000-22w"];
for (const [i, slug] of slugs.entries()) {
  await page.goto(`${BASE}/p/${slug}`, { waitUntil: "networkidle" });
  await wait(600);
  await page.locator('.liquid-btn:has-text("Add to cart"):visible').first().click();
  await page.waitForSelector("[data-rich-toast]", { timeout: 4000 }).catch(() => {});
  await wait(350);
  if (i === 0) {
    const toast = await page.evaluate(() => {
      const t = document.querySelector("[data-rich-toast]");
      if (!t) return null;
      const r = t.getBoundingClientRect();
      return { text: t.textContent, hasImg: !!t.querySelector("img"), right: window.innerWidth - r.right, top: r.top, links: [...t.querySelectorAll("a")].map((a) => a.getAttribute("href")), buttons: [...t.querySelectorAll("button")].map((b) => b.textContent) };
    });
    await page.screenshot({ path: `${OUT}/toast-added.png`, clip: { x: 1040, y: 0, width: 400, height: 140 } });
    check("Add to cart: toast at the top right with photo, 'Added to cart', View cart and Keep shopping", !!toast && toast.hasImg && /Added to cart/.test(toast.text) && toast.links.includes("/cart") && toast.buttons.some((b) => /Keep shopping/.test(b)) && toast.right < 40 && toast.top < 40, JSON.stringify(toast)?.slice(0, 200));
    await page.locator('[data-rich-toast] button:has-text("Keep shopping")').click();
    await wait(200);
    check("Keep shopping dismisses the toast", (await page.locator("[data-rich-toast]").count()) === 0);
  }
}
const badge = await page.locator("a[data-cart-button]").textContent();
check("Header Cart badge counts the items", /3/.test(badge ?? ""), (badge ?? "").trim());

/* ------------------------------------------------------------------ first visit: full animation */
await page.evaluate(TIMER);
await page.locator("a[data-cart-button]").click();
const first = await sequence(page, "first-visit", 4000);
await page.waitForSelector("[data-parcel]", { timeout: 6000 });
await wait(900);
const sc1 = await page.evaluate(() => window.__scene);
const d1 = sc1.last - sc1.first;
check("Header Cart goes to /cart (a real page, no drawer)", new URL(page.url()).pathname === "/cart" && (await page.getByText("Your cart (").count()) === 0);
check("First visit: full sequence, about 1.4s", sc1.mode === "full" && d1 > 1200 && d1 < 2000, `mode ${sc1.mode}, scene on screen ${Math.round(d1)}ms, ${first.length} screenshots`);
await contactSheet(first.filter((_, i, a) => i % Math.max(1, Math.floor(a.length / 8)) === 0).slice(0, 8), `${OUT}/_first-visit-sheet.png`);

/* ------------------------------------------------------------------ layout at 1440 */
await page.screenshot({ path: `${OUT}/cart-1440.png`, fullPage: true });
const layout = await page.evaluate(() => ({
  h1: document.querySelector("h1")?.textContent,
  parcels: document.querySelectorAll("[data-parcel]").length,
  rows: document.querySelectorAll("[data-cart-row]").length,
  imgs: [...document.querySelectorAll("[data-cart-row] img")].map((i) => i.complete && i.naturalWidth > 0),
  summary: document.body.textContent.includes("Pay on delivery") && document.body.textContent.includes("Proceed to checkout"),
  sticky: getComputedStyle(document.querySelector("aside[class*=sticky]")).position,
  hscroll: document.documentElement.scrollWidth > innerWidth,
  rec: document.querySelectorAll("[data-rec-photo]").length,
  seller: [...document.querySelectorAll("[data-parcel] header")].map((h) => h.textContent.replace(/\s+/g, " ").slice(0, 90)),
}));
check("Cart page: title with count, 2 seller parcels, 3 rows with real photos", /My cart · 3 items/.test(layout.h1) && layout.parcels === 2 && layout.rows === 3 && layout.imgs.every(Boolean), `${layout.h1} | ${layout.parcels} parcels | photos ok ${layout.imgs.filter(Boolean).length}/${layout.imgs.length}`);
check("Parcel headers: seller, verified, delivery and arrival", layout.seller.every((s) => /Verified/.test(s) && /Parcel \d · delivery/.test(s) && /arrives/.test(s)), layout.seller[0]);
check("Summary is sticky, no horizontal scroll, recommendations present", layout.sticky === "sticky" && !layout.hscroll && layout.rec >= 4 && layout.summary, `${layout.rec} recommended`);

/* ------------------------------------------------------------------ second visit: short version */
await page.locator('a[aria-label="Freya Trading home"]').first().click();
await page.waitForURL(`${BASE}/`);
await wait(500);
await page.evaluate(TIMER);
await page.locator("a[data-cart-button]").click();
const second = await sequence(page, "second-visit", 3000);
await page.waitForSelector("[data-parcel]", { timeout: 6000 });
const sc2 = await page.evaluate(() => window.__scene);
const d2 = sc2.last - sc2.first;
check("Second visit in the session: short version, about 0.6s", sc2.mode === "short" && d2 > 450 && d2 < 1100, `mode ${sc2.mode}, ${Math.round(d2)}ms`);
await contactSheet(second.slice(0, 4), `${OUT}/_second-visit-sheet.png`, 4);
await wait(800);

/* ------------------------------------------------------------------ select, remove + undo */
const total = async () => (await page.locator("text=Pay on delivery").first().locator("xpath=..").textContent()).replace(/\s+/g, " ");
const totalBefore = await total();
await page.locator('[data-cart-row] input[type="checkbox"]').first().uncheck();
await wait(250);
const totalUnchecked = await total();
check("Unticking an item updates the summary live", totalBefore !== totalUnchecked, `${totalBefore.slice(-22)} → ${totalUnchecked.slice(-22)}`);
await page.locator('[data-cart-row] input[type="checkbox"]').first().check();
await wait(200);
const rowsBefore = await page.locator("[data-cart-row]").count();
await page.locator('[data-cart-row] button:has-text("Remove")').first().click();
await wait(130);
const midH = await page.evaluate(() => [...document.querySelectorAll("[data-cart-row]")].map((r) => Math.round(r.getBoundingClientRect().height)));
await wait(700);
await page.screenshot({ path: `${OUT}/remove-undo-toast.png`, fullPage: false });
const rowsAfter = await page.locator("[data-cart-row]").count();
const undo = page.locator('[data-rich-toast]:has-text("Undo")');
check("Remove collapses the row smoothly and shows an Undo toast", rowsAfter === rowsBefore - 1 && (await undo.count()) === 1 && midH.some((h) => h > 0 && h < 120), `rows ${rowsBefore}→${rowsAfter}, mid-collapse heights ${midH.join(",")}`);
await undo.locator('button:has-text("Undo")').click();
await wait(500);
check("Undo puts the item back", (await page.locator("[data-cart-row]").count()) === rowsBefore);
await page.locator('[data-rich-toast] button[aria-label="Dismiss"]').first().click().catch(() => {});

/* ------------------------------------------------------------------ free-delivery bar */
await page.locator('[data-cart-row] input[type="checkbox"]').nth(2).uncheck();
await wait(1200);
const barA = await page.evaluate(() => ({ w: document.querySelector("[data-free-delivery-fill]").getBoundingClientRect().width, t: document.querySelector("[data-free-delivery-fill]").parentElement.getBoundingClientRect().width, text: document.querySelector("[data-free-delivery]").textContent }));
await page.locator("[data-free-delivery]").screenshot({ path: `${OUT}/free-delivery-partial.png` });
await page.locator('[data-cart-row] input[type="checkbox"]').nth(2).check();
await wait(120);
await page.locator("[data-free-delivery]").screenshot({ path: `${OUT}/free-delivery-filling.png` });
const barMid = await page.evaluate(() => document.querySelector("[data-free-delivery-fill]").getBoundingClientRect().width);
await wait(1200);
const barB = await page.evaluate(() => ({ w: document.querySelector("[data-free-delivery-fill]").getBoundingClientRect().width, text: document.querySelector("[data-free-delivery]").textContent }));
await page.locator("[data-free-delivery]").screenshot({ path: `${OUT}/free-delivery-unlocked.png` });
check("Free-delivery bar fills as items are added, then unlocks", barA.w / barA.t > 0.3 && barA.w / barA.t < 0.99 && /more for free delivery/.test(barA.text) && barB.w / barA.t > 0.99 && /unlocked free delivery/.test(barB.text) && barMid > barA.w - 1 && barMid < barB.w + 1, `${(barA.w / barA.t * 100).toFixed(0)}% → ${(barMid / barA.t * 100).toFixed(0)}% → ${(barB.w / barA.t * 100).toFixed(0)}%`);

/* ------------------------------------------------------------------ voucher */
await page.locator('input[aria-label="Voucher code"]').fill("FREYA100");
await page.locator('.liquid-btn:has-text("Apply")').click();
await wait(700);
check("Voucher FREYA100 applies a discount line", /Voucher FREYA100/.test(await page.locator("aside").first().textContent()));

/* ------------------------------------------------------------------ proceed with the roll-off */
await page.evaluate(() => window.scrollTo(0, 0));
const tClick = Date.now();
await page.locator('aside .liquid-btn:has-text("Proceed to checkout")').click();
await page.waitForSelector("[data-cart-exit]", { timeout: 2000 });
const exitShots = [];
for (let i = 0; i < 4; i++) {
  const f = `${OUT}/proceed-exit-${i}.png`;
  await page.screenshot({ path: f, clip: { x: 360, y: 300, width: 720, height: 260 } }).catch(() => {});
  exitShots.push(f);
}
await page.waitForURL(`${BASE}/checkout`, { timeout: 5000 });
const tNav = Date.now() - tClick;
await page.waitForSelector("text=Order summary", { timeout: 6000 });
check("Proceed to checkout: cart rolls off (about 0.5s) before the checkout page", tNav >= 450 && tNav < 2500, `${tNav}ms to the checkout URL`);
await contactSheet(exitShots, `${OUT}/_proceed-exit-sheet.png`, 4);
const checkoutItems = await page.locator("text=Parcel 1").count();
check("Checkout shows the ticked items and the cart voucher", checkoutItems > 0 && /FREYA100/.test(await page.locator("body").textContent()));

/* ------------------------------------------------------------------ mobile 390 */
const state = await ctx.storageState();
await ctx.close();
const mctx = await browser.newContext({ viewport: { width: 390, height: 844 }, storageState: state, isMobile: true, hasTouch: true });
const mp = await mctx.newPage();
watch(mp);
await mp.goto(`${BASE}/p/neckband-earphones`, { waitUntil: "networkidle" }); // re-seed: the order above removed the items
await wait(500);
await mp.locator('.liquid-btn:has-text("Add to cart"):visible').first().click();
for (const slug of ["wireless-earbuds-active-noise-cancelling", "power-bank-20000-22w"]) {
  await mp.goto(`${BASE}/p/${slug}`, { waitUntil: "networkidle" });
  await wait(500);
  await mp.locator('.liquid-btn:has-text("Add to cart"):visible').first().click();
  await wait(500);
}
await mp.goto(`${BASE}/cart`, { waitUntil: "networkidle" });
await wait(400);
await mp.keyboard.press("Escape");
await mp.waitForSelector("[data-parcel]", { timeout: 6000 });
await wait(900);
await mp.screenshot({ path: `${OUT}/cart-390.png`, fullPage: true });
await mp.screenshot({ path: `${OUT}/cart-390-viewport.png` });
const mob = await mp.evaluate(() => {
  const bar = document.querySelector("[data-mobile-bar]");
  const r = bar?.getBoundingClientRect();
  return { bar: !!bar && r.bottom <= innerHeight + 1 && r.top > innerHeight - 120, hscroll: document.documentElement.scrollWidth > innerWidth, rows: document.querySelectorAll("[data-cart-row]").length };
});
check("Mobile 390px: single column, sticky bottom bar, no horizontal scroll", mob.bar && !mob.hscroll && mob.rows === 3, JSON.stringify(mob));
await mctx.close();

/* ------------------------------------------------------------------ empty cart */
const ectx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const ep = await ectx.newPage();
watch(ep);
await ep.goto(`${BASE}/cart`, { waitUntil: "networkidle" });
await wait(400);
await ep.keyboard.press("Escape");
await ep.waitForSelector("text=Your cart is empty", { timeout: 5000 });
await wait(900);
await ep.screenshot({ path: `${OUT}/cart-empty.png` });
const empty = await ep.evaluate(() => ({ idle: !!document.querySelector('[data-cart-scene="idle"]'), cta: !!document.querySelector('a.liquid-btn')?.textContent, text: document.body.textContent.includes("Find something you love") }));
check("Empty cart: idle cart, 'Your cart is empty', 'Find something you love', Start shopping", empty.idle && empty.text && (await ep.locator('a.liquid-btn:has-text("Start shopping")').count()) === 1);
await ectx.close();

/* ------------------------------------------------------------------ skip with click and Esc */
for (const how of ["click", "Escape"]) {
  const sctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const sp = await sctx.newPage();
  await sp.goto(`${BASE}/cart`, { waitUntil: "domcontentloaded" });
  await sp.waitForSelector('[data-cart-scene]:not([data-cart-scene="idle"])', { timeout: 5000 });
  await wait(250);
  const t0 = Date.now();
  if (how === "click") await sp.mouse.click(300, 400);
  else await sp.keyboard.press("Escape");
  await sp.waitForSelector('[data-cart-scene]:not([data-cart-scene="idle"])', { state: "detached", timeout: 1500 });
  const dt = Date.now() - t0;
  check(`Skip: ${how === "click" ? "clicking anywhere" : "pressing Esc"} ends the animation at once`, dt < 400, `${dt}ms`);
  await sctx.close();
}

/* ------------------------------------------------------------------ reduced motion */
const rctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
const rp = await rctx.newPage();
await rp.addInitScript(() => {
  window.__sawScene = false;
  new MutationObserver(() => document.querySelector("[data-cart-scene]:not([data-cart-scene=idle])") && (window.__sawScene = true)).observe(document, { childList: true, subtree: true });
});
await rp.goto(`${BASE}/p/neckband-earphones`, { waitUntil: "networkidle" });
await wait(500);
await rp.locator('.liquid-btn:has-text("Add to cart"):visible').first().click();
await wait(500);
await rp.goto(`${BASE}/cart`, { waitUntil: "networkidle" });
await rp.waitForSelector("[data-parcel]", { timeout: 4000 });
const rm = await rp.evaluate(() => ({ saw: window.__sawScene, anim: getComputedStyle(document.querySelector("[data-parcel]")).animationName, dur: getComputedStyle(document.querySelector("[data-parcel]")).animationDuration }));
check("Reduced motion: no cart animation, just a quick fade", !rm.saw && rm.anim === "cart-fade" && parseFloat(rm.dur) <= 0.16, JSON.stringify(rm));
await rctx.close();

check("No console or page errors", errors.length === 0, errors.slice(0, 3).join(" | "));
await browser.close();
const failed = results.filter((x) => !x).length;
console.log(`\n${results.length - failed}/${results.length} checks passed`);
process.exit(failed ? 1 : 0);
