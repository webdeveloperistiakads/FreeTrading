/** Part A (view-transition error) + Part C + Part D checks. node scripts/verify-fit.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3200"; const OUT = "screenshots/fit"; fs.mkdirSync(OUT, { recursive: true });
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log((c ? "PASS" : "FAIL") + "  " + n + (d ? "  (" + d + ")" : "")); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch();
const errors = [];
const mk = async (opts = {}) => {
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, ...opts });
  await ctx.addInitScript(() => { Object.defineProperty(navigator, "webdriver", { get: () => false }); sessionStorage.setItem("freya_splash_seen", "1"); sessionStorage.setItem("freya_capsule_seen", "1"); for (const v of ["help", "howto", "track", "returns", "contact", "about", "terms", "privacy", "refund", "ship", "sell", "login", "plans", "spolicy"]) sessionStorage.setItem("freya_pl_" + v, "1"); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); });
  const p = await ctx.newPage();
  p.on("console", (m) => { if (m.type() === "error") errors.push(`${p.url()} ${m.text().slice(0, 140)}`); });
  p.on("pageerror", (e) => errors.push(`${p.url()} PAGEERROR ${e.message.slice(0, 140)}`));
  return [ctx, p];
};

/* ---------- Part A ---------- */
{
  const [ctx, p] = await mk();
  await p.goto(BASE + "/", { waitUntil: "networkidle" }); await wait(500);
  const before = errors.length;
  for (let i = 0; i < 20; i++) { await p.locator('[role="radio"]', { hasText: i % 2 ? "Matte" : "Deep" }).first().click({ force: true }); await wait(60); }
  await wait(2500);
  const th = await p.evaluate(() => [document.documentElement.dataset.theme, document.documentElement.hasAttribute("data-theme-switching")]);
  ok("A2: 20 quick theme toggles, theme still switches, no stuck state", th[0] === "matte" && !th[1], JSON.stringify(th));
  const slugs = ["electronics", "mobiles", "fashion", "bags-shoes", "home-kitchen", "furniture", "beauty", "groceries", "watches", "sports"];
  for (const s of slugs) { p.goto(BASE + "/c/" + s).catch(() => {}); await wait(250); }
  for (const f of ["/help", "/terms", "/returns", "/about", "/sell"]) { p.goto(BASE + f).catch(() => {}); await wait(250); }
  await wait(2500);
  for (const s of slugs.slice(0, 5)) { await p.goto(BASE + "/"); await p.locator(`.cn-track a[href="/c/${s}"]`).first().click().catch(() => {}); await wait(120); }
  await wait(2500);
  await p.goto(BASE + "/", { waitUntil: "networkidle" });
  await p.locator('[role="radio"]', { hasText: "Deep" }).first().click({ force: true });
  const other = await ctx.newPage(); await other.goto("about:blank"); await wait(1200); await p.bringToFront(); await wait(1500);
  ok("A: no TimeoutError / Unhandled rejection from toggling, fast navigation or tab switch", !errors.slice(before).some((e) => /Timeout|Transition was aborted|Unhandled/i.test(e)), errors.slice(before).slice(0, 3).join(" | "));
  await ctx.close();
  const [c2, q] = await mk({ reducedMotion: "reduce" }); await q.goto(BASE + "/", { waitUntil: "networkidle" }); await wait(400);
  await q.locator('[role="radio"]', { hasText: "Deep" }).first().click({ force: true });
  ok("A5: reduced motion: theme switches instantly", (await q.evaluate(() => document.documentElement.dataset.theme)) === "deep");
  await c2.close();
  const [c3, r] = await mk(); await r.goto(BASE + "/", { waitUntil: "networkidle" });
  ok("A: main no longer carries a view-transition name", await r.evaluate(() => getComputedStyle(document.querySelector("main")).viewTransitionName === "none"));
  await c3.close();
}

/* ---------- Part C ---------- */
for (const [w, theme] of [[1440, "deep"], [1440, "matte"], [900, "deep"], [390, "matte"]]) {
  const [ctx, p] = await mk({ viewport: { width: w, height: 900 } }); await ctx.addInitScript((t) => localStorage.setItem("ft-theme", t), theme);
  await p.goto(BASE + "/categories", { waitUntil: "networkidle" }); await p.locator(".cats-grid").scrollIntoViewIfNeeded(); await wait(1800);
  const s = await p.evaluate(() => {
    const cards = [...document.querySelectorAll(".cat-card")];
    const tops = [...new Set(cards.map((c) => Math.round(c.getBoundingClientRect().top)))];
    const sameH = tops.every((t) => new Set(cards.filter((c) => Math.round(c.getBoundingClientRect().top) === t).map((c) => Math.round(c.getBoundingClientRect().height))).size === 1);
    return { n: cards.length, icons: document.querySelectorAll(".cat-card svg.ci").length, imgs: document.querySelectorAll(".cat-card img").length, sameH, oneLine: [...document.querySelectorAll(".cat-chips")].every((c) => c.scrollHeight <= c.clientHeight + 2), cols: getComputedStyle(document.querySelector(".cats-grid")).gridTemplateColumns.split(" ").length, over: document.documentElement.scrollWidth - innerWidth, sub: document.querySelector("main p").textContent };
  });
  ok(`/categories @${w} ${theme}: 13 cards, icons only, equal-height rows, one-line chips`, s.n === 13 && s.icons === 13 && s.imgs === 0 && s.sameH && s.oneLine && s.over <= 0, JSON.stringify(s));
  if (w === 1440 || w === 390) await p.screenshot({ path: `${OUT}/categories-${w}-${theme}.png`, fullPage: true });
  await ctx.close();
}
{
  const [ctx, p] = await mk(); await p.goto(BASE + "/categories", { waitUntil: "networkidle" }); await wait(1500);
  await p.fill('input[aria-label="Filter categories"]', "rice"); await wait(300);
  const names = await p.locator(".cat-name b").allInnerTexts(); ok('filter "rice": Home & kitchen + Groceries', names.length === 2 && names.includes("Groceries") && names.includes("Home & kitchen"), names.join(","));
  await p.fill('input[aria-label="Filter categories"]', "zzz"); await wait(300); ok('filter "zzz": empty message', (await p.locator(".cats-empty").count()) === 1);
  await p.fill('input[aria-label="Filter categories"]', ""); await wait(300);
  await p.locator(".cat-card").nth(3).hover(); await wait(900);
  const h = await p.evaluate(() => { const c = document.querySelectorAll(".cat-card")[3]; return { t: getComputedStyle(c).transform, go: getComputedStyle(c.querySelector(".cat-go")).backgroundColor, name: getComputedStyle(c.querySelector(".cat-name b")).color }; });
  ok("card hover: lift, orange name, arrow button fills orange", /matrix/.test(h.t) && /248, 107, 27/.test(h.go) && /248, 107, 27/.test(h.name), JSON.stringify(h));
  await p.screenshot({ path: `${OUT}/categories-hover.png`, clip: { x: 0, y: 0, width: 1440, height: 640 } });
  await p.goto(BASE + "/", { waitUntil: "networkidle" }); await p.locator("#shop-by-category").scrollIntoViewIfNeeded(); await wait(1000);
  const v = p.locator(".vab").first();
  await v.hover(); await wait(800);
  const vv = await v.evaluate((e) => ({ fill: getComputedStyle(e.querySelector(".vab-fill")).transform, col: getComputedStyle(e).color, arrow: getComputedStyle(e.querySelector(".vab-arrow")).transform }));
  ok("ViewAllButton hover: gradient fills L→R, text white, arrow circle rotates", /matrix\(1, 0, 0, 1/.test(vv.fill) && /255, 255, 255/.test(vv.col) && /matrix/.test(vv.arrow), JSON.stringify(vv));
  const left = await p.evaluate(() => ({ vab: document.querySelectorAll(".vab").length, text: [...document.querySelectorAll("main a")].filter((a) => /(view all|see all|all categories) ?→?$/i.test(a.textContent.trim()) && !a.classList.contains("vab")).length }));
  ok("home: view-all links are all ViewAllButton", left.vab >= 3 && left.text === 0, JSON.stringify(left));
  await ctx.close();
}

/* ---------- Part D ---------- */
const W = [390, 768, 1024, 1366, 1440, 1920, 2560, 3840];
const PAGES = ["/", "/c/electronics", "/categories", "/p/wireless-earbuds-active-noise-cancelling", "/cart", "/search?q=a", "/medicine", "/flash-sale", "/wishlist", "/help", "/how-to-buy", "/track-order", "/returns", "/contact", "/about", "/terms", "/sell", "/seller/login", "/seller/plans", "/account/orders", "/does-not-exist"];
const bad = [];
const info = {};
for (const w of W) {
  const [ctx, p] = await mk({ viewport: { width: w, height: Math.round(w * 0.6) } });
  for (const path of PAGES) {
    await p.goto(BASE + path, { waitUntil: "load" }).catch(() => {}); await wait(w >= 2560 ? 600 : 350);
    const o = await p.evaluate(() => ({ over: document.documentElement.scrollWidth - innerWidth, fs: parseFloat(getComputedStyle(document.documentElement).fontSize), cw: document.querySelector(".container-page")?.getBoundingClientRect().width ?? 0 }));
    if (o.over > 1) bad.push(`${w} ${path} +${o.over}`);
    if (path === "/") { info[w] = o; if ([390, 1366, 1920, 3840].includes(w)) await p.screenshot({ path: `${OUT}/home-${w}.png` }); }
  }
  await ctx.close();
}
ok("D: no horizontal scroll on 21 pages at 390/768/1024/1366/1440/1920/2560/3840", bad.length === 0, bad.slice(0, 10).join(", "));
ok("D: root font size follows the scale (15 / ~16 / ~18.5 / 28)", info[390].fs === 15 && Math.abs(info[1440].fs - 16) < 0.3 && Math.abs(info[1920].fs - 18.5) < 0.3 && info[3840].fs === 28, JSON.stringify(Object.fromEntries(Object.entries(info).map(([k, v]) => [k, v.fs]))));
ok("D: at 1920 the container is ~92% of the screen", Math.abs(info[1920].cw / 1920 - 0.92) < 0.03, (info[1920].cw / 1920).toFixed(3));
{
  const cols = {};
  for (const w of [390, 900, 1200, 1400, 1800, 2560]) { const [ctx, p] = await mk({ viewport: { width: w, height: 900 } }); await p.goto(BASE + "/c/electronics", { waitUntil: "networkidle" }); cols[w] = await p.evaluate(() => getComputedStyle(document.querySelector(".pc-grid")).gridTemplateColumns.split(" ").length); await ctx.close(); }
  ok("D: product grid 2 / 3 / 4 / 5 / 5 / 6 columns", JSON.stringify(cols) === JSON.stringify({ 390: 2, 900: 3, 1200: 4, 1400: 5, 1800: 5, 2560: 6 }), JSON.stringify(cols));
}
const real = errors.filter((e) => !/does-not-exist|404/.test(e));
ok("no console errors", real.length === 0, real.slice(0, 4).join(" | "));
await b.close(); console.log(`\n${res.filter(Boolean).length}/${res.length} passed`); process.exit(res.every(Boolean) ? 0 : 1);
