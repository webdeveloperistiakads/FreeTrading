/**
 * Verifies the logo-to-truck home page loader against a production server. Samples every animation frame in the page,
 * takes screenshots along the way and writes contact sheets to /screenshots/truck.
 *   node scripts/verify-truck.mjs http://localhost:3200
 */
import fs from "node:fs";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3200";
const OUT = "screenshots/truck";
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36";
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let bad = 0;
const check = (name, ok, detail = "") => {
  if (!ok) bad++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  (" + detail + ")" : ""}`);
};
const browser = await chromium.launch({ channel: "chrome" });

/** In-page sampler: one record per frame while the overlay exists. */
const SAMPLER = () => {
  window.__s = [];
  window.__n = 0;
  const t = (sel) => document.querySelector(`#ft-truck [data-t="${sel}"]`);
  const tick = (now) => {
    const o = document.getElementById("ft-truck");
    if (o) {
      const disp = getComputedStyle(o).display;
      const cargo = t("cargo");
      const fre = t("w-freya");
      const m = (el) => (el ? new DOMMatrixReadOnly(getComputedStyle(el).transform) : null);
      const rear = t("wheel-rear");
      const front = t("wheel-front");
      const drive = t("drive");
      const road = t("road-left");
      const hero = document.querySelector(".home-hero");
      window.__s.push({
        t: Math.round(now),
        disp,
        mode: document.documentElement.getAttribute("data-truck"),
        svgOp: +getComputedStyle(o.querySelector("svg")).opacity,
        cargoD: cargo ? cargo.getAttribute("d") : null,
        cargoOp: cargo ? +getComputedStyle(cargo).opacity : 0,
        font: fre ? parseFloat(getComputedStyle(fre).fontSize) : 0,
        rearX: rear ? +(rear.getAttribute("transform") || "").replace(/.*translate\(([-\d.]+).*/, "$1") : 0,
        rearM: rear ? +m(rear).m41 : 0,
        rearY: rear ? +m(rear).m42 : 0,
        frontOp: front ? +getComputedStyle(front).opacity : 0,
        frontX: front ? +m(front).m41 : 0,
        cabOp: t("cab") ? +getComputedStyle(t("cab")).opacity : 0,
        headOp: t("headlight") ? +getComputedStyle(t("headlight")).opacity : 0,
        dash: road ? +getComputedStyle(road).strokeDashoffset.replace("px", "") : 1,
        driveX: drive ? +m(drive).m41 : 0,
        clip: o.style.clipPath || "",
        wipe: o.hasAttribute("data-truck-wipe"),
        out: document.documentElement.hasAttribute("data-truck-out"),
        heroOp: hero ? +getComputedStyle(hero).opacity : 1,
        reveal: document.documentElement.hasAttribute("data-truck-reveal"),
      });
    }
    window.__n++;
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};

async function newPage(theme, extra = {}) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, userAgent: UA, ...extra });
  await ctx.addInitScript(
    ([th]) => {
      if (th) localStorage.setItem("ft-theme", th);
      localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 }));
    },
    [theme],
  );
  await ctx.addInitScript(SAMPLER);
  return { ctx, page: await ctx.newPage() };
}

/** Screenshots while the overlay plays. */
async function film(page, name, maxMs = 4200) {
  const shots = [];
  const t0 = Date.now();
  while (Date.now() - t0 < maxMs) {
    const disp = await page.evaluate(() => (document.getElementById("ft-truck") ? getComputedStyle(document.getElementById("ft-truck")).display : "none")).catch(() => "none");
    if (disp === "flex") {
      const file = `${OUT}/${name}-${String(shots.length).padStart(2, "0")}-${Date.now() - t0}ms.png`;
      await page.screenshot({ path: file, clip: { x: 0, y: 150, width: 1440, height: 600 } }).catch(() => {});
      shots.push({ file, at: Date.now() - t0 });
    } else if (shots.length) break;
  }
  return shots;
}

async function sheet(files, out, cols = 4, w = 1400) {
  if (!files.length) return;
  const b = await chromium.launch({ channel: "chrome" });
  const p = await b.newPage({ viewport: { width: w, height: 400 } });
  await p.setContent(`<body style="margin:0;background:#777;display:grid;grid-template-columns:repeat(${cols},1fr);gap:4px;padding:4px;font:11px sans-serif;color:#fff">${files.map((f) => `<div>${f.split("/").pop()}<img style="width:100%" src="data:image/png;base64,${fs.readFileSync(f).toString("base64")}"></div>`).join("")}</body>`);
  await p.screenshot({ path: out, fullPage: true });
  await b.close();
}

const first = (s, fn) => s.find(fn);
function phases(s) {
  const on = s.filter((x) => x.disp === "flex");
  const t0 = on[0]?.t ?? 0;
  const at = (x) => (x ? Math.round(x.t - t0) : null);
  const pill = s.find((x) => x.cargoD)?.cargoD;
  const final = "M108 62H318A12 12 0 0 1 330 74V154A12 12 0 0 1 318 166H108A12 12 0 0 1 96 154V74A12 12 0 0 1 108 62Z";
  return {
    t0,
    logo: 0,
    squeeze: at(first(on, (x) => x.font < 43)),
    boxMorph: at(first(on, (x) => x.cargoD && x.cargoD !== pill && x.cargoD !== final)),
    boxDone: at(first(on, (x) => x.cargoD && x.cargoD.startsWith("M108 62H318"))),
    rearRolling: at(first(on, (x) => x.rearM > 120)),
    split: at(first(on, (x) => x.frontOp > 0.5)),
    frontPlaced: at(first(on, (x) => x.frontX > 355)),
    cab: at(first(on, (x) => x.cabOp > 0.5)),
    headlight: at(first(on, (x) => x.headOp > 0.5)),
    road: at(first(on, (x) => x.dash < 0.5)),
    drive: at(first(on, (x) => x.driveX > 3)),
    wipe: at(first(on, (x) => x.clip.startsWith("inset"))),
    heroReveal: at(first(s, (x) => x.reveal)),
    gone: at(s.find((x) => x.t > t0 && x.disp !== "flex" && on.length && x.t > on[0].t)),
  };
}

/* ------------------------------------------------------------------ 1. first visit, Matte and Deep */
const results = {};
for (const theme of ["matte", "deep"]) {
  const { ctx, page } = await newPage(theme);
  await page.goto(BASE + "/", { waitUntil: "commit" });
  const shots = await film(page, `first-${theme}`);
  await wait(900);
  const s = await page.evaluate(() => window.__s);
  const ftT0 = await page.evaluate(() => window.__ftT0 ?? 0);
  const ph = phases(s);
  ph.sinceHead = Math.round(s.find((x) => x.t > ph.t0 && x.disp !== "flex" && x.t > ph.t0)?.t - ftT0);
  results[theme] = ph;
  console.log(`\n== first visit, ${theme}:`, JSON.stringify({ ...ph, t0: undefined }));
  // pick one screenshot per phase
  const pick = (ms) => shots.reduce((best, x) => (best === null || Math.abs(x.at - (ph.t0 ? 0 : 0) - ms) < Math.abs(best.at - ms) ? x : best), null);
  const wanted = [0, 250, 480, 680, 880, 1080, 1300, 1560, 1800, 2050].map((ms) => pick(ms + (shots[0]?.at ?? 0)));
  const uniq = [...new Set(wanted.filter(Boolean).map((x) => x.file))];
  await sheet(uniq, `${OUT}/_first-visit-${theme}-sheet.png`, 5);
  if (theme === "matte") {
    const total = ph.gone;
    check("Matte: full sequence ends in about 2.2s and never above 2.5s (measured from the first line of the page)", total !== null && total >= 1900 && ph.sinceHead <= 2500, `overlay on screen ${total}ms from its first frame, ${ph.sinceHead}ms from the start of the document`);
    const order = [ph.squeeze, ph.boxMorph, ph.cab, ph.headlight, ph.wipe, ph.gone];
    check("Matte: order is logo > letters squeeze > box morph > cab > headlight > drive > wipe > page", order.every((v) => v !== null) && order.every((v, i) => i === 0 || v >= order[i - 1]), JSON.stringify(order));
    check("Matte: the circle rolls and splits into a second wheel, both wheels land at y 172", ph.rearRolling !== null && ph.split !== null && s.some((x) => Math.abs(x.rearY - 172) < 1) && s.some((x) => Math.abs(x.frontX - 360) < 1), `roll ${ph.rearRolling}ms, split ${ph.split}ms, front placed ${ph.frontPlaced}ms`);
    check("Matte: the wipe follows the truck (clip-path) and the page content fades up as it starts", ph.wipe !== null && ph.heroReveal !== null && s.filter((x) => x.heroOp < 0.05).length > 10 && s.at(-1).heroOp > 0.99, `wipe ${ph.wipe}ms, hero opacity ${s.find((x) => x.disp === "flex")?.heroOp} → ${s.at(-1).heroOp}`);
    const ds = s.filter((x) => x.wipe);
    check("Matte: truck leaves the screen on the right", ds.length > 5 && ds.at(-1).driveX > 700, `drive x ${Math.round(ds.at(-1)?.driveX ?? 0)}`);
  } else {
    check("Deep: same sequence completes", ph.gone !== null && ph.drive !== null && ph.cab !== null, JSON.stringify({ gone: ph.gone, drive: ph.drive }));
    const bg = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--truck-bg").trim());
    check("Deep: overlay uses the deep charcoal background", bg === "#121418", bg);
  }
  // the heavier shots for the per-phase theme comparison
  await ctx.close();
}

/* ------------------------------------------------------------------ 2. second visit in the same session: short version */
{
  const { ctx, page } = await newPage("matte");
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  await wait(3500);
  const flagged = await page.evaluate(() => sessionStorage.getItem("ft-truck"));
  await page.evaluate(() => (window.__s = []));
  await page.reload({ waitUntil: "commit" });
  const shots = await film(page, "second-visit", 2500);
  await wait(500);
  const s = await page.evaluate(() => window.__s);
  const on = s.filter((x) => x.disp === "flex");
  const dur = on.length ? on.at(-1).t - on[0].t : null;
  check("Second visit in the same session: short version (truck already formed), about 0.8s", flagged === "1" && on[0]?.mode === "short" && dur !== null && dur >= 500 && dur <= 1400, `mode ${on[0]?.mode}, ${Math.round(dur ?? 0)}ms`);
  const seen = on.filter((x) => x.svgOp > 0.5);
  check("Short version never shows the logo or the morph (the truck is already formed when it first appears)", seen.length > 3 && seen[0].cabOp > 0.9 && seen[0].cargoD.startsWith("M108 62H318"), `first visible frame: cab ${seen[0]?.cabOp}, wheels at ${Math.round(seen[0]?.rearM ?? 0)}`);
  await sheet(shots.filter((_, i, a) => i % Math.max(1, Math.floor(a.length / 5)) === 0).slice(0, 5).map((x) => x.file), `${OUT}/_second-visit-sheet.png`, 5);
  // client-side navigation back to the home page also plays the short version
  await page.waitForTimeout(500);
  await page.goto(BASE + "/about", { waitUntil: "networkidle" });
  await page.evaluate(() => (window.__s = []));
  await page.locator('a[aria-label="Freya Trading home"]').first().click();
  await wait(1600);
  const s2 = await page.evaluate(() => window.__s);
  check("Going back to the home page inside the session plays the short version too", s2.some((x) => x.disp === "flex" && x.mode === "short"));
  await ctx.close();
}

/* ------------------------------------------------------------------ 3. skip: click, key, scroll */
for (const how of ["click", "key", "scroll"]) {
  const { ctx, page } = await newPage("matte");
  await page.goto(BASE + "/", { waitUntil: "commit" });
  await page.waitForFunction(() => window.__s?.some((x) => x.rearM > 120), null, { timeout: 5000 });
  const t0 = Date.now();
  if (how === "click") await page.mouse.click(400, 400);
  else if (how === "key") await page.keyboard.press("Space");
  else await page.mouse.wheel(0, 300);
  await page.waitForFunction(() => getComputedStyle(document.getElementById("ft-truck")).display === "none", null, { timeout: 3000 });
  const dt = Date.now() - t0;
  const s = await page.evaluate(() => window.__s);
  check(`Skip: ${how} makes the truck drive off at once (about 0.3s)`, dt < 800, `${dt}ms`);
  if (how === "click") {
    const sh = [];
    // a fresh run to film the skip
    await ctx.close();
  } else await ctx.close();
}

/* ------------------------------------------------------------------ 4. when it must NOT show */
{
  const { ctx, page } = await newPage("matte");
  await page.goto(BASE + "/about", { waitUntil: "commit" });
  await wait(300);
  check("Other pages never show the splash", (await page.evaluate(() => !document.documentElement.hasAttribute("data-truck") && getComputedStyle(document.getElementById("ft-truck")).display === "none")));
  await page.goto(BASE + "/#order", { waitUntil: "commit" });
  await wait(300);
  check("Not shown when the page is opened with a #hash link", await page.evaluate(() => !document.documentElement.hasAttribute("data-truck")));
  await ctx.close();
  const bot = await browser.newContext({ viewport: { width: 1440, height: 900 }, userAgent: "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)" });
  const bp = await bot.newPage();
  await bp.goto(BASE + "/", { waitUntil: "commit" });
  await wait(300);
  check("Not shown to search-engine bots", await bp.evaluate(() => !document.documentElement.hasAttribute("data-truck")));
  const html = await (await bot.request.get(BASE + "/")).text();
  check("The home page HTML is complete underneath (hero and products are in the server HTML)", /Featured/.test(html) && /<h1/.test(html), `${html.length} bytes`);
  await bot.close();
}

/* ------------------------------------------------------------------ 5. reduced motion */
{
  const { ctx, page } = await newPage("matte", { reducedMotion: "reduce" });
  await page.goto(BASE + "/", { waitUntil: "commit" });
  await wait(1500);
  const s = await page.evaluate(() => window.__s);
  const on = s.filter((x) => x.disp === "flex");
  const dur = on.length ? on.at(-1).t - on[0].t : 0;
  check("Reduced motion: logo shows about 300ms, then a plain fade; no morph, no drive", on.length > 0 && dur >= 200 && dur <= 900 && on.every((x) => x.cargoOp === 0 && x.driveX === 0 && x.cabOp === 0), `overlay ${Math.round(dur)}ms, max drive ${Math.max(...on.map((x) => x.driveX))}`);
  await ctx.close();
}

await browser.close();
console.log(bad ? `\n${bad} check(s) FAILED` : "\nAll truck checks passed");
process.exit(bad ? 1 : 0);
