/**
 * Measures how smooth the theme-switch animation is: records every animation frame while switching
 * Deep <-> Matte and reports frame count, the slowest frame, frames slower than 33ms (visible stutter)
 * and long main-thread tasks (>50ms). Run against a running production server:
 *   node scripts/measure-theme-switch.mjs http://localhost:3200
 */
import { chromium } from "@playwright/test";

const base = process.argv[2] ?? "http://localhost:3200";
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
await page.addInitScript(() => localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })));
await page.goto(base + "/", { waitUntil: "networkidle" });
await page.waitForTimeout(1500);

async function run(label, radio) {
  await page.evaluate(() => {
    window.__frames = []; window.__long = 0;
    new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__long += e.duration > 50 ? 1 : 0; }).observe({ entryTypes: ["longtask"] });
    let last = performance.now();
    const loop = (t) => { window.__frames.push(t - last); last = t; if (window.__run) requestAnimationFrame(loop); };
    const id = (window.__id = (window.__id ?? 0) + 1); window.__run = true; const loop2 = (t) => { if (window.__id !== id) return; window.__frames.push(t - last); last = t; if (window.__run) requestAnimationFrame(loop2); }; requestAnimationFrame(loop2);
  });
  const target = page.getByRole("radio", { name: radio });
  await target.hover(); // a real user hovers before clicking
  await page.waitForTimeout(350);
  await target.click();
  await page.waitForTimeout(2200);
  const r = await page.evaluate(() => { window.__run = false; const f = window.__frames.slice(2); return { frames: f.length, maxMs: Math.round(Math.max(...f)), over33: f.filter((d) => d > 33).length, over50: f.filter((d) => d > 50).length, avgMs: +(f.reduce((a, b) => a + b, 0) / f.length).toFixed(1), longTasks: window.__long }; });
  console.log(label, JSON.stringify(r));
}
await run("-> Deep ", "Deep");
await run("-> Matte", "Matte");
await run("-> Deep ", "Deep");
await run("-> Matte", "Matte");
await browser.close();
