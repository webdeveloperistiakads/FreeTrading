/** Screenshots of the pharmacy zone. node scripts/shot-pharmacy.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3000"; const OUT = "screenshots/pharmacy"; fs.mkdirSync(OUT, { recursive: true });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch();
const mk = async (theme, vp) => {
  const c = await b.newContext({ viewport: vp });
  await c.addInitScript((t) => { sessionStorage.setItem("freya_splash_seen", "1"); sessionStorage.setItem("freya_capsule_seen", "1"); localStorage.setItem("ft-theme", t); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); }, theme);
  return c;
};
for (const [theme, vp, tag] of [["deep", { width: 1440, height: 900 }, "deep"], ["matte", { width: 1440, height: 900 }, "matte"], ["deep", { width: 390, height: 844 }, "mobile"]]) {
  const c = await mk(theme, vp); const p = await c.newPage(); const errs = []; p.on("console", (m) => m.type() === "error" && errs.push(m.text().slice(0, 140))); p.on("pageerror", (e) => errs.push(e.message.slice(0, 140)));
  await p.goto(BASE + "/", { waitUntil: "networkidle" }); await wait(1500);
  await p.screenshot({ path: `${OUT}/home-top-${tag}.png` });
  const band = p.locator("section.pb"); await band.scrollIntoViewIfNeeded(); await wait(1400);
  const y = await band.evaluate((el) => el.getBoundingClientRect().top + scrollY - 80); await p.evaluate((y) => scrollTo(0, y), y); await wait(1200);
  await p.screenshot({ path: `${OUT}/home-pharmacy-${tag}.png` });
  await p.locator("#popular-medicine").scrollIntoViewIfNeeded(); await wait(1300); await p.screenshot({ path: `${OUT}/home-popular-${tag}.png` });
  await p.goto(BASE + "/medicine", { waitUntil: "networkidle" }); await wait(2500);
  await p.screenshot({ path: `${OUT}/medicine-${tag}.png`, fullPage: true });
  console.log(tag, "console errors:", errs.length, errs.slice(0, 3));
  await c.close();
}
await b.close();
