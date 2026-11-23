/** Screenshots of the error pages next to the design file. node scripts/shot-errors.mjs http://localhost:3000 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3000";
const DESIGN = "file:///" + path.join(os.homedir(), "Downloads", "freya-error-pages-design.html").replace(/\\/g, "/");
const OUT = "screenshots/errors";
fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch();
const mk = async (theme, vp, extra = {}) => {
  const c = await b.newContext({ viewport: vp, ...extra });
  await c.addInitScript((t) => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-theme", t); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); }, theme);
  return c;
};
const real = { "404": "/this-does-not-exist", "500": "/dev/errors?s=500", offline: "/dev/errors?s=offline", maintenance: "/dev/errors?s=maintenance", gone: "/p/argan-hair-oil-200-ml" };
for (const theme of ["deep", "matte"]) {
  const c = await mk(theme, { width: 1440, height: 900 });
  const p = await c.newPage();
  const states = theme === "deep" ? Object.keys(real) : ["404"];
  for (const s of states) {
    await p.goto(BASE + real[s], { waitUntil: "networkidle" });
    await p.waitForTimeout(2200);
    await p.screenshot({ path: `${OUT}/${s}-${theme}.png`, fullPage: s === "404" || s === "gone" });
    await p.goto(`${DESIGN}?s=${s}&t=${theme}`, { waitUntil: "load" });
    await p.waitForTimeout(2200);
    await p.screenshot({ path: `${OUT}/design-${s}-${theme}.png` });
  }
  await c.close();
}
{
  const c = await mk("deep", { width: 390, height: 844 });
  const p = await c.newPage();
  await p.goto(BASE + "/this-does-not-exist", { waitUntil: "networkidle" });
  await p.waitForTimeout(2200);
  await p.screenshot({ path: `${OUT}/404-mobile.png`, fullPage: true });
  await c.close();
}
await b.close();
