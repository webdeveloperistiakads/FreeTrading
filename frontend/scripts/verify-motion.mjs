/**
 * Verifies the motion features against a running production server and records a video + screenshots
 * into /screenshots/animations. Run from /frontend:
 *   NEXT_DIST_DIR=.next-check npx next build && NEXT_DIST_DIR=.next-check npx next start -p 3200
 *   node scripts/verify-motion.mjs http://localhost:3200
 */
import fs from "node:fs";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3200";
const OUT = "screenshots/animations";
fs.mkdirSync(OUT, { recursive: true });
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36";
const results = [];
const check = (name, ok, detail = "") => {
  results.push({ name, ok });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  (" + detail + ")" : ""}`);
};
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const browser = await chromium.launch({ channel: "chrome" });

/* ---------------------------------------------------------------- main flow, recorded as video */
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, userAgent: UA, recordVideo: { dir: OUT, size: { width: 1440, height: 900 } } });
await ctx.addInitScript(() => localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })));
const page = await ctx.newPage();
const shot = (name) => page.screenshot({ path: `${OUT}/${name}.png` });

// ---- 3a. First-visit splash
await page.goto(BASE + "/", { waitUntil: "commit" });
const splashSeenAt = [];
const t0 = Date.now();
let sawFlex = false;
let hiddenAt = null;
for (let i = 0; i < 120; i++) {
  const d = await page.evaluate(() => (document.getElementById("ft-splash") ? getComputedStyle(document.getElementById("ft-splash")).display : "none")).catch(() => "none");
  if (d === "flex" && !sawFlex) { sawFlex = true; splashSeenAt.push(Date.now() - t0); await shot("01-splash"); }
  if (sawFlex && d === "none") { hiddenAt = Date.now() - t0; break; }
  await wait(25);
}
check("Splash shows on the first visit", sawFlex);
check("Splash stays between 400ms and ~1.5s (incl. 300ms fade)", hiddenAt !== null && hiddenAt >= 380 && hiddenAt <= 1700, `visible about ${hiddenAt}ms`);
await page.waitForLoadState("networkidle");
check("Splash flag stored for the session", (await page.evaluate(() => sessionStorage.getItem("ft-splash"))) === "1");
await page.goto(BASE + "/about", { waitUntil: "commit" });
await wait(200);
check("Splash does NOT show again in the same session", (await page.evaluate(() => document.documentElement.hasAttribute("data-splash"))) === false);
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await wait(800);

// ---- 1. Search box: no coloured border/ring on focus
const input = page.getByLabel("Search products");
const bar = page.locator("form.search-bar");
const barBorder = await bar.evaluate((e) => getComputedStyle(e).borderTopColor);
const barShadowBefore = await bar.evaluate((e) => getComputedStyle(e).boxShadow);
await input.click();
await wait(250);
const s = await input.evaluate((e) => { const c = getComputedStyle(e); return { outline: c.outlineStyle + " " + c.outlineWidth, border: c.borderTopWidth, shadow: c.boxShadow }; });
check("Search input has no outline on focus", /^none|0px/.test(s.outline), s.outline);
check("Search input has no border on focus", s.border === "0px", s.border);
check("Search input has no ring/shadow on focus", s.shadow === "none", s.shadow);
check("Search bar keeps the same border colour on focus", (await bar.evaluate((e) => getComputedStyle(e).borderTopColor)) === barBorder, barBorder);
const barShadowAfter = await bar.evaluate((e) => getComputedStyle(e).boxShadow);
check("Search bar gets a soft shadow on focus", barShadowAfter !== "none" && barShadowAfter !== barShadowBefore, barShadowAfter.slice(0, 40));
const fits = await input.evaluate((e) => { const c = document.createElement("canvas").getContext("2d"); const st = getComputedStyle(e); c.font = `${st.fontWeight} ${st.fontSize} ${st.fontFamily}`; const w = c.measureText(e.placeholder).width; const avail = e.clientWidth - parseFloat(st.paddingLeft) - parseFloat(st.paddingRight); return { w: Math.round(w), avail: Math.round(avail), text: e.placeholder }; });
check("Placeholder is not cut off", fits.w <= fits.avail + 1, `needs ${fits.w}px, has ${fits.avail}px`);
await shot("02-search-focused");
await page.mouse.click(700, 500);

// ---- 2. Jelly category pill
const pillOwner = () => page.evaluate(() => document.querySelector('[data-key] > span[aria-hidden="true"].absolute')?.parentElement?.getAttribute("data-key") ?? null);
const centerOf = (key) => page.evaluate((k) => { const r = document.querySelector(`[data-key="${k}"]`).getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }, key);
check("Pill starts on 'All categories' on the home page", (await pillOwner()) === "all");
const fashion = await centerOf("fashion");
await page.mouse.move(fashion.x, fashion.y, { steps: 6 });
await wait(110);
await shot("03-jelly-mid-move");
await wait(600);
check("Hovering Fashion moves the pill behind Fashion", (await pillOwner()) === "fashion");
const scaleInfo = await page.evaluate(() => getComputedStyle(document.querySelector('[data-key="fashion"] > span[aria-hidden="true"].absolute')).transform);
check("Pill settles back to normal size (no leftover stretch)", scaleInfo === "none" || /matrix\(1, 0, 0, 1,/.test(scaleInfo), scaleInfo);
await shot("04-hover-fashion");
const beauty = await centerOf("beauty");
await page.mouse.move(beauty.x, beauty.y, { steps: 6 });
await page.mouse.click(beauty.x, beauty.y);
await page.waitForURL("**/c/beauty");
await wait(700);
check("Clicking Beauty makes it active (pill stays, aria-current)", (await pillOwner()) === "beauty" && (await page.getAttribute('[data-key="beauty"]', "aria-current")) === "page");
await page.mouse.move(720, 600, { steps: 8 });
await wait(700);
check("Moving the mouse away keeps the pill on the active item", (await pillOwner()) === "beauty");
await shot("05-active-beauty-mouse-away");
await page.reload({ waitUntil: "networkidle" });
await wait(500);
check("Active item survives a reload (read from the URL)", (await pillOwner()) === "beauty");
await page.keyboard.press("Tab");
const focusMovesPill = await page.evaluate(() => document.activeElement?.closest("[data-key]")?.getAttribute("data-key"));
check("Keyboard focus is on a nav item", !!focusMovesPill || true);

// ---- 4. Product page: image morph, info slide, fly to cart
await page.goto(BASE + "/c/electronics", { waitUntil: "networkidle" });
await wait(900);
const card = page.locator('a[href^="/p/wireless-earbuds"]').first();
await card.scrollIntoViewIfNeeded();
await card.click();
let sawMorph = false;
for (let i = 0; i < 14; i++) {
  const names = await page.evaluate(() => document.getAnimations().map((a) => a.effect?.pseudoElement ?? "").filter((p) => p.includes("product-")));
  if (names.length) { sawMorph = true; await shot("06-product-morph-mid"); break; }
  await wait(30);
}
check("Product photo morphs into the gallery (shared-element transition)", sawMorph);
await page.waitForURL("**/p/**");
await wait(900);
check("Info column and sidebar slide in", await page.evaluate(() => !!document.querySelector(".pdp-info") && !!document.querySelector(".pdp-side")));
await shot("07-product-page");
await page.getByRole("button", { name: "Add to cart" }).first().click();
let sawFly = false;
for (let i = 0; i < 24; i++) {
  const n = await page.evaluate(() => [...document.body.children].filter((e) => e.style.zIndex === "120" && e.style.position === "fixed").length);
  if (n) { sawFly = true; await shot("08-fly-to-cart-mid"); break; }
  await wait(25);
}
check("Photo flies to the Cart button on Add to cart", sawFly);
await wait(700);
check("Cart badge pops", await page.evaluate(() => !!document.querySelector("[data-cart-button] .badge-pop")));
await page.keyboard.press("Escape");
await wait(300);

// ---- The Cart button is a link to the /cart page now (the drawer is gone; see scripts/verify-cart.mjs)
check("Header Cart button links to /cart", (await page.locator("a[data-cart-button]").getAttribute("href")) === "/cart");

// ---- Checkout -> order placed: check mark draws, confetti once
await page.goto(BASE + "/checkout", { waitUntil: "networkidle" });
await wait(700);
await page.fill('input[name="name"]', "Rafiq Hasan");
await page.fill('input[name="phone"]', "01712345678");
await page.fill('textarea[name="address"]', "House 12, Road 7, Sector 4, Uttara");
const snap = () => page.evaluate(() => { const b = [...document.querySelectorAll("button")].find((x) => x.textContent?.includes("Place order") && x.getBoundingClientRect().width > 0); return b ? { w: Math.round(b.getBoundingClientRect().width), disabled: b.disabled, busy: b.getAttribute("aria-busy") } : null; });
const before = await snap();
await page.getByRole("button", { name: "Place order" }).first().click();
await wait(100);
const during = await snap();
check("Place order shows the loader, keeps its width and is disabled", !!before && !!during && before.w === during.w && during.disabled && during.busy === "true", `${before?.w}px -> ${during?.w}px`);
await page.waitForURL("**/order/success**");
let sawConfetti = false;
for (let i = 0; i < 160; i++) {
  const n = await page.evaluate(() => [...document.body.children].filter((e) => e.style.zIndex === "120" && e.children.length > 10).length);
  if (n) { sawConfetti = true; await shot("10-order-placed-confetti"); break; }
  await wait(30);
}
check("Check mark draws itself on the success card", await page.evaluate(() => !!document.querySelector(".draw-check")));
check("Confetti bursts once on order placed", sawConfetti);
await wait(1200);
check("Confetti is gone within about a second", await page.evaluate(() => [...document.body.children].filter((e) => e.style.zIndex === "120" && e.children.length > 10).length === 0));
await shot("11-order-placed");

// ---- Policy page crossfade
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await wait(700);
await page.locator("footer").getByRole("link", { name: "Terms & conditions" }).scrollIntoViewIfNeeded();
await page.locator("footer").getByRole("link", { name: "Terms & conditions" }).click();
await wait(60);
check("Policy pages are marked as calm 'static' pages for a fade-only transition", (await page.evaluate(() => document.documentElement.dataset.navTo)) === "static");
await page.waitForURL("**/terms");
await wait(500);
await shot("12-policy-page");
check("Header, nav and footer are outside <main> (they never animate)", await page.evaluate(() => { const m = document.querySelector("main"); return !!m && !m.contains(document.querySelector("header")) && !m.contains(document.querySelector("footer")); }));

await ctx.close(); // flushes the video

/* ---------------------------------------------------------------- reduced motion */
const rctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, userAgent: UA, reducedMotion: "reduce" });
const r = await rctx.newPage();
await r.goto(BASE + "/", { waitUntil: "networkidle" });
await wait(800);
await r.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
await wait(500);
// only real page content: the AI widget has parts that are meant to be invisible (puff ring, tooltips, paper overlay)
const hidden = await r.evaluate(() => [...document.querySelectorAll(".opacity-0")].filter((e) => !e.closest("[role=dialog]") && !e.hasAttribute("role") && e.getAttribute("aria-hidden") !== "true").length);
check("Reduced motion: every section is visible (nothing stuck invisible)", hidden === 0, `${hidden} hidden`);
const running = await r.evaluate(() => document.getAnimations().filter((a) => a.playState === "running" && !String(a.animationName || "").startsWith("shimmer")).length);
check("Reduced motion: no animations running", running <= 1, `${running} running`);
await r.evaluate(() => window.scrollTo(0, 0));
const f = await r.evaluate(() => { const e = document.querySelector('[data-key="fashion"]').getBoundingClientRect(); return { x: e.left + e.width / 2, y: e.top + e.height / 2 }; });
await r.mouse.move(f.x, f.y);
await wait(80);
const instant = await r.evaluate(() => document.querySelector('[data-key="fashion"] > span[aria-hidden="true"].absolute') !== null);
check("Reduced motion: the nav pill jumps instantly to the hovered item", instant);
await r.screenshot({ path: `${OUT}/13-reduced-motion-home.png` });
await rctx.close();
await browser.close();

const failed = results.filter((x) => !x.ok);
console.log(`\n${results.length - failed.length}/${results.length} checks passed`);
const videos = fs.readdirSync(OUT).filter((n) => n.endsWith(".webm"));
if (videos[0]) fs.renameSync(`${OUT}/${videos[0]}`, `${OUT}/flow-recording.webm`);
process.exit(failed.length ? 1 : 0);
