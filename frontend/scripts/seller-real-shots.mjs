/** Screenshots of every Seller Center screen on the real API: 1280 and 360 wide, Light and Dark. Reads only. */
import fs from "node:fs";
import { chromium, open, OUT, WEB } from "./seller-real-lib.mjs";
const b = await chromium.launch();
fs.mkdirSync(OUT, { recursive: true });
for (const f of fs.readdirSync(OUT)) if (/\.(jpg|png)$/.test(f)) fs.rmSync(`${OUT}/${f}`);
const hide = "nextjs-portal, [data-nextjs-dev-tools-button], #__next-build-watcher { display: none !important; }";
const made = [];
for (const width of [1280, 360]) for (const theme of ["light", "dark"]) {
  const { page, ctx, problems } = await open(b, { width, height: width === 360 ? 780 : 900, theme });
  const shot = async (name, opts = {}) => { await page.addStyleTag({ content: hide }); await page.waitForTimeout(500); const file = `${name}-${width}-${theme}.jpg`; await page.screenshot({ path: `${OUT}/${file}`, type: "jpeg", quality: 82, ...opts }); made.push(file); };
  const go = async (path, ready) => { await page.goto(WEB + path, { waitUntil: "networkidle" }); if (ready) await page.waitForSelector(ready, { timeout: 15000 }); await page.waitForTimeout(900); };
  await go("/seller", "[data-tile]"); await shot("dashboard", { fullPage: true });
  await go("/seller/orders", "tbody tr[data-row]"); await shot("orders", { fullPage: true });
  for (const [name, text] of [["new", "New"], ["to-pack", "To pack"], ["packed", "Packed"], ["shipped", "Shipped"]]) {
    await go("/seller/orders", "tbody tr[data-row]");
    const row = page.locator("tbody tr[data-row]", { has: page.locator(`td[data-label=Status]`, { hasText: new RegExp(`^\s*${text}\s*$`) }) }).first();
    if (await row.count()) { await row.click(); await page.getByRole("dialog").waitFor(); await page.waitForTimeout(900); await shot(`order-drawer-${name}`); await page.keyboard.press("Escape"); }
  }
  await go("/seller/products", "tbody tr"); await shot("products", { fullPage: true });
  await page.locator("tbody tr", { hasText: "Bean bag" }).click(); await page.waitForURL(/\/seller\/products\/[0-9a-f-]{36}/); await page.waitForTimeout(1800); await shot("product-edit", { fullPage: true });
  await go("/seller/products/new"); await shot("product-add", { fullPage: true });
  await go("/seller/payouts", "[data-tile]"); await shot("payouts", { fullPage: true });
  await go("/seller/returns", "tbody tr"); await shot("returns", { fullPage: true });
  await page.locator("tbody tr").first().click(); await page.getByRole("dialog").waitFor(); await page.waitForTimeout(900); await shot("return-drawer");
  if (problems.length) console.log(width, theme, "problems:", problems);
  await ctx.close();
}
console.log(made.length, "pictures in", OUT);
await b.close();
