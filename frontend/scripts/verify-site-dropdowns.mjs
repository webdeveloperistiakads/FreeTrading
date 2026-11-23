/** The dropdowns on the real pages. node scripts/verify-site-dropdowns.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3000"; const OUT = "screenshots/dropdowns-site"; fs.mkdirSync(OUT, { recursive: true });
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log((c ? "PASS" : "FAIL") + "  " + n + (d ? "  (" + d + ")" : "")); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch();
const mk = async (theme, vp = { width: 1440, height: 900 }) => {
  const c = await b.newContext({ viewport: vp });
  await c.addInitScript((t) => { sessionStorage.setItem("freya_splash_seen", "1"); sessionStorage.setItem("ft-cart-seen", "1"); localStorage.setItem("ft-theme", t); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); localStorage.setItem("ft-cart", JSON.stringify({ state: { items: [{ productId: "p4", qty: 1 }], saved: [], unselected: [], voucher: null }, version: 0 })); }, theme);
  return c;
};
for (const theme of ["deep", "matte"]) {
  const ctx = await mk(theme); const p = await ctx.newPage(); const errs = []; p.on("pageerror", (e) => errs.push(e.message.slice(0, 120)));
  await p.goto(BASE + "/", { waitUntil: "networkidle" }); await wait(1500);
  // account menu
  await p.getByRole("button", { name: /Account menu/ }).first().click(); await wait(800); await p.screenshot({ path: `${OUT}/${theme}-account-menu.png` });
  if (theme === "deep") {
    ok("account menu: menu role + items", (await p.getByRole("menuitem").count()) >= 6, String(await p.getByRole("menuitem").count()));
    await p.getByRole("button", { name: "Matte", exact: true }).click(); await wait(1600);
    ok("account menu: theme switch works and the menu stays open", (await p.evaluate(() => document.documentElement.dataset.theme)) === "matte" && (await p.getByRole("menu").count()) === 1);
    await p.getByRole("button", { name: "Deep", exact: true }).click(); await wait(1600);
  }
  await p.keyboard.press("Escape"); await wait(500);
  // search scope
  await p.locator('[aria-label="Search in"]').first().click(); await wait(800); await p.screenshot({ path: `${OUT}/${theme}-search-scope.png` });
  if (theme === "deep") { await p.getByRole("option", { name: /Fashion/ }).click(); await wait(900); ok("search scope: choosing a category updates the trigger", (await p.locator('[aria-label="Search in"]').first().textContent())?.includes("Fashion")); }
  else await p.keyboard.press("Escape");
  await wait(500);
  // mega menu
  await p.getByRole("button", { name: /All categories/ }).last().hover(); await wait(700);
  await p.locator(".dd-mega-left a", { hasText: "Mobiles" }).hover(); await wait(300); await p.locator(".dd-mega-left a", { hasText: "Fashion" }).hover(); await wait(800); await p.screenshot({ path: `${OUT}/${theme}-mega-menu.png` });
  if (theme === "deep") ok("mega menu: opens on hover with the active category pane", (await p.locator(".dd-mega-pane[data-on=true]").count()) === 1);
  await p.keyboard.press("Escape"); await p.mouse.move(700, 500); await wait(800);
  // sort on a category page
  await p.goto(BASE + "/c/electronics", { waitUntil: "networkidle" }); await wait(1200);
  await p.locator('[aria-label="Sort by"]').first().click(); await wait(800); await p.screenshot({ path: `${OUT}/${theme}-sort-by.png` });
  if (theme === "deep") ok("sort: 6 options", (await p.getByRole("option").count()) === 6, String(await p.getByRole("option").count()));
  await p.keyboard.press("Escape"); await wait(400);
  // cart: delivery area
  await p.goto(BASE + "/cart", { waitUntil: "networkidle" }); await wait(2200);
  await p.locator('[aria-label="Delivery area"]').first().click(); await wait(800); await p.screenshot({ path: `${OUT}/${theme}-delivery-area.png` }); await p.keyboard.press("Escape"); await wait(400);
  // checkout: district
  await p.goto(BASE + "/checkout", { waitUntil: "networkidle" }); await wait(1500);
  await p.locator('[aria-label="District"]').first().click(); await wait(600); await p.keyboard.type("ba", { delay: 60 }); await wait(700); await p.screenshot({ path: `${OUT}/${theme}-district-typing.png` });
  if (theme === "deep") {
    await p.keyboard.press("Control+A"); await p.keyboard.press("Backspace"); await wait(300);
    const all = await p.locator(".dd-panel [cmdk-item]").count(); ok("district: all 64 when the search is empty", all === 64, String(all));
    await p.keyboard.type("khul"); await wait(300); await p.keyboard.press("Enter"); await wait(900);
    ok("district: Khulna chosen", (await p.locator('[aria-label="District"]').first().textContent())?.includes("Khulna"));
    await p.locator('[aria-label="Area or thana"]').first().click(); await wait(600);
    ok("area: lists the areas of Khulna", (await p.getByText("Sonadanga").count()) > 0); await p.keyboard.press("Escape"); await wait(300);
  } else await p.keyboard.press("Escape");
  // product variant
  await p.goto(BASE + "/p/wireless-earbuds-active-noise-cancelling", { waitUntil: "networkidle" }); await wait(1500);
  await p.locator('[aria-label="Colour"]').first().click(); await wait(800); await p.screenshot({ path: `${OUT}/${theme}-product-variant.png` }); await p.keyboard.press("Escape"); await wait(300);
  // orders: action menu flips upward near the bottom
  await p.goto(BASE + "/account/orders", { waitUntil: "networkidle" }); await wait(1500);
  const btns = p.locator('button[aria-label^="More actions for order"]'); const n = await btns.count();
  await btns.nth(n - 1).evaluate((el) => el.scrollIntoView({ block: "end" })); await wait(400); await btns.nth(n - 1).click(); await wait(800);
  const side = await p.locator(".dd-panel").first().getAttribute("data-side"); await p.screenshot({ path: `${OUT}/${theme}-order-actions.png` });
  if (theme === "deep") ok("order action menu opens upward on the last row", side === "top", "data-side=" + side);
  await p.keyboard.press("Escape"); await wait(300);
  // no native select anywhere
  if (theme === "deep") {
    let native = 0; const pages = ["/", "/c/electronics", "/search?q=watch", "/flash-sale", "/cart", "/checkout", "/p/wireless-earbuds-active-noise-cancelling", "/account/orders", "/wishlist"];
    for (const u of pages) { await p.goto(BASE + u, { waitUntil: "domcontentloaded" }); await wait(1800); native += await p.evaluate(() => [...document.querySelectorAll("select")].filter((s) => s.getAttribute("aria-hidden") !== "true" && s.offsetParent !== null && getComputedStyle(s).visibility !== "hidden").length); }
    ok("no visible native select on key pages", native === 0, native + " found");
  }
  ok(theme + ": no page errors", errs.length === 0, errs.join(" | ")); await ctx.close();
}
await b.close(); console.log(res.every(Boolean) ? "ALL PASS" : "SOME FAILED");
