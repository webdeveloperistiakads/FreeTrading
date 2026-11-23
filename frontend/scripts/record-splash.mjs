import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3200";
const OUT = "screenshots/splash"; fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch();
for (const theme of ["deep", "matte"]) {
  const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir: `${OUT}/vid-${theme}`, size: { width: 1280, height: 720 } } });
  await ctx.addInitScript((t) => { Object.defineProperty(navigator, "webdriver", { get: () => false }); localStorage.setItem("ft-theme", t); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); }, theme);
  const p = await ctx.newPage();
  await p.goto(BASE + "/", { waitUntil: "commit" });
  const first = await p.evaluate(() => [document.documentElement.dataset.splash, !!document.getElementById("fs-splash")]);
  await p.waitForSelector("#fs-splash", { state: "detached", timeout: 6000 });
  await p.waitForTimeout(800);
  await p.reload(); await p.waitForTimeout(600);
  const again = await p.evaluate(() => !!document.getElementById("fs-splash"));
  console.log(theme, "first-visit data-splash/overlay:", first, "| reload shows loader:", again);
  await ctx.close();
  const f = fs.readdirSync(`${OUT}/vid-${theme}`)[0]; fs.renameSync(`${OUT}/vid-${theme}/${f}`, `${OUT}/first-visit-${theme}.webm`); fs.rmdirSync(`${OUT}/vid-${theme}`);
}
await b.close();
