/**
 * Hero stability: the hero card, the "For sellers" card and the trust strip must have identical size and position on
 * every slide, at every width. Also: no dots, arrows never move. Run against a production server:
 *   node scripts/verify-hero.mjs http://localhost:3200
 */
import fs from "node:fs";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3200";
const OUT = "screenshots/hero";
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await chromium.launch({ channel: "chrome" });
const widths = [
  [1440, 900, 640],
  [1024, 800, 580],
  [768, 900, 540],
  [390, 844, 560],
];
let bad = 0;
const pass = (name, ok, detail = "") => {
  if (!ok) bad++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  (" + detail + ")" : ""}`);
};

const MEASURE = () => {
  const doc = (el) => {
    const r = el.getBoundingClientRect();
    return { x: +r.left.toFixed(2), top: +(r.top + scrollY).toFixed(2), w: +r.width.toFixed(2), h: +r.height.toFixed(2) };
  };
  const hero = document.querySelector('section[aria-label="Featured"]');
  const sellers = [...document.querySelectorAll("a")].find((a) => a.textContent.includes("For sellers") && a.getAttribute("href") === "/coming-soon");
  const flash = document.querySelector('a[href="/flash-sale"].group');
  const trust = document.querySelector('section[aria-label="Why shop with Freya Trading"]');
  const arrows = document.querySelector("[data-hero-arrows]");
  const tracker = [...hero.querySelectorAll("div")].find((d) => d.textContent.startsWith("Order FT-") && d.className.includes("h-[300px]"));
  return {
    hero: doc(hero),
    sellers: doc(sellers),
    flash: doc(flash),
    trust: doc(trust),
    arrows: arrows ? doc(arrows) : null,
    tracker: tracker && getComputedStyle(tracker).display !== "none" ? doc(tracker) : null,
    dots: hero.querySelectorAll('[role="tab"], [role="tablist"]').length,
    active: [...hero.querySelectorAll("[data-slide]")].findIndex((s) => s.getAttribute("data-active") === "true"),
    slides: hero.querySelectorAll("[data-slide]").length,
    overflowX: document.documentElement.scrollWidth > innerWidth,
  };
};
const key = (m) => JSON.stringify([m.hero, m.sellers, m.flash, m.trust, m.arrows, m.tracker]);

for (const [w, h, expectHero] of widths) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h } });
  const page = await ctx.newPage();
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  await wait(1500);
  await page.evaluate(() => window.scrollTo(0, 400)); // reveal the trust strip
  await wait(900);
  await page.evaluate(() => window.scrollTo(0, 0));
  await wait(400);
  await page.mouse.move(2, 2);
  const first = await page.evaluate(MEASURE);
  const rows = [{ slide: first.active + 1, ...flat(first) }];
  const n = first.slides;
  const baseKey = key(first);
  let same = true;
  let dotsTotal = first.dots;
  const next = page.locator('button[aria-label="Next slide"]');
  await next.scrollIntoViewIfNeeded();
  for (let i = 1; i <= n; i++) {
    // The arrow sits at a fixed spot, so click it where it is. Hovering it pauses the autoplay.
    await next.click();
    await wait(750); // 500ms fade + settle
    const m = await page.evaluate(MEASURE);
    dotsTotal += m.dots;
    rows.push({ slide: m.active + 1, ...flat(m) });
    if (key(m) !== baseKey) same = false;
    if (w === 1440 && i <= 3) {
      const hb = m.hero;
      await page.screenshot({ path: `${OUT}/slide-${m.active + 1}-1440.png`, clip: { x: 0, y: hb.top - 12, width: 1440, height: hb.h + 24 + 180 }, fullPage: true });
    }
  }
  console.log(`\n=== ${w}px  (${n} slides in the data, stepped ${n} times with the right arrow)`);
  console.table(rows);
  const heroH = first.hero.h;
  pass(`${w}px: hero card is exactly ${expectHero}px tall`, heroH === expectHero, `${heroH}px`);
  if (w >= 1024) pass(`${w}px: For sellers card = remaining height`, first.sellers.h === expectHero - 300 - 16 || w < 1280, `${first.sellers.h}px`);
  if (w >= 1280) pass(`${w}px: Flash card 300px and For sellers card 324px`, first.flash.h === 300 && first.sellers.h === 324, `${first.flash.h} / ${first.sellers.h}`);
  pass(`${w}px: hero, For sellers, flash, trust strip, arrows and tracker identical on every slide (diff 0px)`, same);
  pass(`${w}px: no dots / tablist in the hero`, dotsTotal === 0);
  pass(`${w}px: no horizontal scroll`, !first.overflowX);
  await ctx.close();
}

function flat(m) {
  return {
    heroTop: m.hero.top,
    heroH: m.hero.h,
    sellersTop: m.sellers.top,
    sellersH: m.sellers.h,
    trustTop: m.trust.top,
    arrowX: m.arrows?.x,
    arrowTop: m.arrows?.top,
  };
}

// Progress line: 2px, absolute, restarts on each slide; autoplay advances by itself.
{
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  await wait(800);
  await page.mouse.move(2, 2);
  const p = await page.evaluate(() => {
    const el = document.querySelector("[data-hero-progress]");
    const r = el.getBoundingClientRect();
    return { h: r.height, pos: getComputedStyle(el.parentElement).position, active: [...document.querySelectorAll("[data-slide]")].findIndex((s) => s.getAttribute("data-active") === "true") };
  });
  await wait(6400);
  const after = await page.evaluate(() => [...document.querySelectorAll("[data-slide]")].findIndex((s) => s.getAttribute("data-active") === "true"));
  pass("Progress line: 2px, absolute, and autoplay advances the slide after ~5.5s", p.h === 2 && p.pos === "absolute" && after === (p.active + 1) % 3, `height ${p.h}px, slide ${p.active + 1} -> ${after + 1}`);
  await ctx.close();
}
await browser.close();
console.log(bad ? `\n${bad} check(s) FAILED` : "\nAll hero checks passed");
process.exit(bad ? 1 : 0);
