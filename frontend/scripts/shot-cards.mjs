import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3000"; const OUT = "screenshots/cards"; fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch();
async function ctx(theme, vp) {
  const c = await b.newContext({ viewport: vp });
  await c.addInitScript((t) => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-theme", t); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); }, theme);
  return c;
}
for (const theme of ["deep", "matte"]) {
  const c = await ctx(theme, { width: 1440, height: 900 }); const p = await c.newPage();
  const errs = []; p.on("console", (m) => m.type() === "error" && errs.push(m.text().slice(0, 160)));
  await p.goto(BASE + "/", { waitUntil: "networkidle" }); await p.waitForTimeout(800);
  for (const [id, n] of [["shop-by-category", "categories"], ["flash-sale", "flash"], ["best-sellers", "best"]]) {
    const sec = p.locator(`section[aria-labelledby="${id}"]`); await sec.scrollIntoViewIfNeeded(); await p.waitForTimeout(1200);
    await sec.screenshot({ path: `${OUT}/${theme}-${n}.png` });
  }
  if (theme === "matte") {
    const card = p.locator('section[aria-labelledby="best-sellers"] article').first(); await card.scrollIntoViewIfNeeded(); await p.waitForTimeout(600);
    await card.screenshot({ path: `${OUT}/card-rest.png` });
    await card.hover(); await p.waitForTimeout(900); const bx = await card.boundingBox();
    await p.screenshot({ path: `${OUT}/card-hover.png`, clip: { x: bx.x - 20, y: bx.y - 20, width: bx.width + 40, height: bx.height + 50 } });
    const fl = p.locator('section[aria-labelledby="flash-sale"] article').first(); await fl.scrollIntoViewIfNeeded(); await p.waitForTimeout(600); await fl.screenshot({ path: `${OUT}/card-flash.png` });
  }
  console.log(theme, "console errors:", errs.length, errs.slice(0, 3));
  await c.close();
}
{ const c = await ctx("matte", { width: 390, height: 844 }); const p = await c.newPage();
  await p.goto(BASE + "/", { waitUntil: "networkidle" }); await p.waitForTimeout(800);
  const sec = p.locator('section[aria-labelledby="best-sellers"]'); await sec.scrollIntoViewIfNeeded(); await p.waitForTimeout(1500);
  await p.screenshot({ path: `${OUT}/mobile-best.png` }); await c.close(); }
await b.close();
