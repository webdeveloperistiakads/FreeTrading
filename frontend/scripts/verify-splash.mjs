/**
 * Verifies the first-visit loader: frames at 0.3s / 0.9s / finished (Deep + Matte, desktop + 390px), reload = no loader,
 * click skips, reduced motion. Run: node scripts/verify-splash.mjs http://localhost:3000
 */
import fs from "node:fs";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3000";
const OUT = "screenshots/splash";
fs.mkdirSync(OUT, { recursive: true });
const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36";
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const results = [];
const check = (n, ok, d = "") => { results.push(ok); console.log(`${ok ? "PASS" : "FAIL"}  ${n}${d ? "  (" + d + ")" : ""}`); };

const browser = await chromium.launch();
const ctxFor = async (theme, vp, extra = {}) => {
  const ctx = await browser.newContext({ viewport: vp, userAgent: UA, ...extra });
  await ctx.addInitScript((t) => {
    Object.defineProperty(navigator, "webdriver", { get: () => false });
    try { if (!localStorage.getItem("ft-theme")) localStorage.setItem("ft-theme", t); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); } catch {}
  }, theme);
  return ctx;
};

for (const [theme, vp, tag] of [["matte", { width: 1440, height: 900 }, "desktop-matte"], ["deep", { width: 1440, height: 900 }, "desktop-deep"], ["matte", { width: 390, height: 844 }, "mobile-matte"], ["deep", { width: 390, height: 844 }, "mobile-deep"]]) {
  const ctx = await ctxFor(theme, vp);
  const page = await ctx.newPage();
  const errs = [];
  page.on("console", (m) => m.type() === "error" && errs.push(m.text()));
  const t0 = Date.now();
  await page.goto(BASE + "/", { waitUntil: "commit" });
  await page.waitForSelector("#fs-splash", { state: "attached", timeout: 5000 });
  const firstFrameVisible = await page.evaluate(() => getComputedStyle(document.getElementById("fs-splash")).display === "grid");
  if (tag === "desktop-matte") check("Overlay visible on the first frame", firstFrameVisible);
  const marks = [300, 900];
  for (const m of marks) { await wait(Math.max(0, m - (Date.now() - t0))); await page.screenshot({ path: `${OUT}/${tag}-${m}ms.png` }); }
  let gone = null;
  while (Date.now() - t0 < 5000) {
    if (!(await page.evaluate(() => !!document.getElementById("fs-splash")).catch(() => true))) { gone = Date.now() - t0; break; }
    await wait(30);
  }
  check(`${tag}: overlay removed from DOM`, gone !== null, `after ~${gone}ms incl. dev compile/load`);
  await wait(700);
  await page.screenshot({ path: `${OUT}/${tag}-done.png` });
  check(`${tag}: scroll restored`, await page.evaluate(() => getComputedStyle(document.documentElement).overflow !== "hidden"));
  if (tag === "desktop-matte") {
    await page.reload({ waitUntil: "commit" });
    await wait(150);
    check("Reload in same tab: no loader", await page.evaluate(() => !document.documentElement.hasAttribute("data-splash") && getComputedStyle(document.getElementById("fs-splash") ?? document.body).display !== "grid"));
    await wait(2000);
    check("No aria-controls hydration mismatch", !errs.some((e) => /hydrat/i.test(e) && /aria-controls/.test(e)), errs.filter((e) => /hydrat/i.test(e)).join(" | ").replace(/s+/g," ").slice(-900));
  }
  await ctx.close();
}

{ // click skips at once
  const ctx = await ctxFor("matte", { width: 1440, height: 900 });
  const page = await ctx.newPage();
  await page.goto(BASE + "/", { waitUntil: "commit" });
  await page.waitForSelector("#fs-splash.fs", { timeout: 5000 });
  await wait(400);
  const t = Date.now();
  await page.mouse.click(300, 300);
  await page.waitForSelector("#fs-splash", { state: "detached", timeout: 3000 });
  check("Click skips the loader", Date.now() - t < 1200, `${Date.now() - t}ms`);
  await ctx.close();
}
{ // reduced motion
  const ctx = await ctxFor("deep", { width: 1440, height: 900 }, { reducedMotion: "reduce" });
  const page = await ctx.newPage();
  await page.goto(BASE + "/", { waitUntil: "commit" });
  await page.waitForSelector("#fs-splash.fs", { timeout: 5000 });
  await wait(200);
  await page.screenshot({ path: `${OUT}/reduced-motion.png` });
  const offset = await page.evaluate(() => getComputedStyle(document.querySelector("#fs-splash .s")).strokeDashoffset);
  check("Reduced motion: truck already drawn", parseFloat(offset) === 0, `dashoffset ${offset}`);
  await page.waitForSelector("#fs-splash", { state: "detached", timeout: 4000 });
  check("Reduced motion: fades out", true);
  await ctx.close();
}
await browser.close();
console.log(results.every(Boolean) ? "ALL PASS" : "SOME FAILED");
process.exit(results.every(Boolean) ? 0 : 1);
