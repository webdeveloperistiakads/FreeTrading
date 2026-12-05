/**
 * The home page's hero, looked at in a real browser: every width in both themes. Fails if the hero is
 * missing, empty, without its photo or buttons, or if the page logs an error.
 *
 *   SITE=http://localhost:3000 node scripts/shot-hero.mjs [folder] [name-prefix]
 */
import { mkdirSync } from "node:fs";
import { join, resolve } from "node:path";
import { chromium } from "playwright";

const site = process.env.SITE ?? "http://localhost:3000";
const folder = resolve(process.argv[2] ?? "../docs/fixes/hero-banner");
const prefix = process.argv[3] ?? "hero";
mkdirSync(folder, { recursive: true });

const browser = await chromium.launch();
let bad = 0;
for (const theme of ["dark", "light"]) {
  for (const width of [1920, 1440, 768, 390]) {
    const context = await browser.newContext({ viewport: { width, height: width < 500 ? 844 : 1080 } });
    await context.addInitScript((chosen) => {
      localStorage.setItem("freya-theme", chosen);
      sessionStorage.setItem("freya_splash_seen", "1");
    }, theme);
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message.slice(0, 200)));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text().replace(/\s+/g, " ").slice(0, 200)); });
    page.on("response", (r) => { if (r.status() >= 400) errors.push(`${r.status()} ${r.url().slice(0, 120)}`); });
    await page.goto(site, { waitUntil: "load", timeout: 180_000 });
    await page.locator("[data-slide][data-active='true']").waitFor({ timeout: 60_000 });
    await page.waitForFunction(() => {
      const img = document.querySelector("[data-slide][data-active='true'] img");
      return img && img.complete && img.naturalWidth > 0;
    }, null, { timeout: 60_000 }).catch(() => null);
    await page.waitForTimeout(900);
    const seen = await page.evaluate(() => {
      const slide = document.querySelector("[data-slide][data-active='true']");
      const box = slide.getBoundingClientRect();
      const img = slide.querySelector("img");
      return {
        theme: document.documentElement.dataset.theme,
        size: `${Math.round(box.width)}x${Math.round(box.height)}`,
        big: box.height > 400 && box.width > 300,
        photo: Boolean(img && img.naturalWidth > 0),
        headline: slide.querySelector("h1, p")?.textContent?.trim() ?? "",
        buttons: [...slide.querySelectorAll("a")].map((a) => a.textContent.replace("→", "").trim()),
        sideways: document.documentElement.scrollWidth > window.innerWidth,
      };
    });
    await page.screenshot({ path: join(folder, `${prefix}-${width}-${theme}.jpg`), type: "jpeg", quality: 72 });
    const ok = seen.big && seen.photo && seen.headline && seen.buttons.length > 0 && seen.theme === theme && !seen.sideways && errors.length === 0;
    if (!ok) bad += 1;
    console.log(`${ok ? "ok  " : "FAIL"} ${width} ${theme}: ${seen.size} photo=${seen.photo} "${seen.headline}" [${seen.buttons.join(" | ")}]${seen.sideways ? " scrolls sideways" : ""}`);
    for (const e of [...new Set(errors)].slice(0, 5)) console.log(`       ${e}`);
    await context.close();
  }
}
await browser.close();
process.exit(bad ? 1 : 0);
