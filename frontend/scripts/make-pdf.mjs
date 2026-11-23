/** Places one order, downloads its invoice PDF and renders page 1 to a PNG. node scripts/make-pdf.mjs [out.png] */
import fs from "node:fs";
import { execFileSync } from "node:child_process";
import { chromium } from "@playwright/test";
const OUT = "screenshots/order-flow"; const png = process.argv[2] ?? `${OUT}/pdf-download.png`;
const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
await ctx.addInitScript(() => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-cart", JSON.stringify({ state: { items: [{ productId: "p4", qty: 1 }], saved: [], unselected: [], voucher: null }, version: 0 })); });
const p = await ctx.newPage(); await p.goto("http://localhost:3000/checkout", { waitUntil: "networkidle" }); await p.waitForTimeout(1200);
await p.getByPlaceholder("e.g. Rafiq Hasan").fill("Rafiq Hasan"); await p.locator('input[autocomplete="tel-national"]').fill("+8801712345678"); await p.locator("textarea").fill("House 12, Road 7, Sector 4, Uttara. Near Rajuk College gate, 3rd floor");
await p.getByRole("button", { name: /Place order/ }).first().click(); await p.waitForURL(/order\/success\/FT-/, { waitUntil: "commit", timeout: 20000 }); await p.waitForSelector(".inv-sheet");
const [dl] = await Promise.all([p.waitForEvent("download", { timeout: 40000 }), p.getByRole("button", { name: "Download PDF" }).click()]);
await dl.saveAs(`${OUT}/${dl.suggestedFilename()}`); console.log("saved", dl.suggestedFilename()); await b.close();
execFileSync("node", ["scripts/render-pdf.mjs", `${OUT}/Freya-Invoice-INV-2026-004218.pdf`, png], { stdio: "inherit" });
