/**
 * Takes desktop (1440px) and mobile (390px) screenshots of the key pages into /screenshots.
 * Run from /frontend after `npm run build`:  node scripts/screenshots.mjs
 */
import { spawn } from "node:child_process";
import fs from "node:fs";
import { chromium } from "@playwright/test";

const PORT = 3200, BASE = `http://localhost:${PORT}`;
const server = spawn("npx", ["next", "start", "-p", String(PORT)], { stdio: "ignore", shell: true });
for (let i = 0; i < 60; i++) { try { await fetch(BASE); break; } catch { await new Promise((r) => setTimeout(r, 500)); } }

fs.mkdirSync("screenshots", { recursive: true });
let browser;
for (const channel of ["chrome", "msedge"]) { try { browser = await chromium.launch({ channel }); break; } catch {} }
if (!browser) throw new Error("No Chrome or Edge found for Playwright");

const cart = JSON.stringify({ state: { items: [{ productId: "p1", variantId: "midnight-black", qty: 1 }, { productId: "p16", qty: 1 }] }, version: 0 });
const sizes = [["1440", 1440, 900], ["390", 390, 844]];

for (const [tag, width, height] of sizes) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
  await ctx.addInitScript((c) => { localStorage.setItem("ft-cart", c); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); }, cart);
  const page = await ctx.newPage();
  const shot = async (name, full = false) => { await page.waitForTimeout(900); await page.screenshot({ path: `screenshots/${name}-${tag}.png`, fullPage: full }); };
  const go = async (url) => { await page.goto(BASE + url, { waitUntil: "networkidle" }); await page.evaluate(() => document.fonts.ready); };

  await go("/"); await shot("home", true);
  await go("/p/wireless-earbuds-active-noise-cancelling"); await shot("product", true);
  await go("/c/electronics"); await shot("category", true);
  await go("/checkout"); await shot("checkout", true);
  await go("/track");
  await page.fill('input[name="phone"]', "01712345678"); await page.fill('input[name="orderId"]', "FT-261109-0042"); await page.getByRole("button", { name: "Track order" }).click();
  await page.waitForSelector("text=Pay on delivery"); await shot("track", true);
  await go("/account/orders"); await shot("my-orders", true);
  await go("/lp/earbuds"); await shot("landing", true);
  await go("/");
  await page.click('button[aria-label^="Open"]'); await page.fill('input[aria-label="Message"]', "earbuds under ৳2,000"); await page.keyboard.press("Enter");
  await page.waitForSelector("text=Add to cart", { timeout: 8000 }).catch(() => {}); await shot("ai-widget");
  await ctx.close();
}
await browser.close();
spawn("taskkill", ["/pid", String(server.pid), "/T", "/F"], { stdio: "ignore" });
console.log("saved", fs.readdirSync("screenshots").length, "screenshots");
process.exit(0);
