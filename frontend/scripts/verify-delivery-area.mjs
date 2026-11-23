/** Task 1 checks: node scripts/verify-delivery-area.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3000"; const OUT = "screenshots/checkout"; fs.mkdirSync(OUT, { recursive: true });
const KID = "p4";
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log((c ? "PASS" : "FAIL") + "  " + n + (d ? "  (" + d + ")" : "")); };
const b = await chromium.launch();
const mk = async (theme, vp) => {
  const c = await b.newContext({ viewport: vp });
  await c.addInitScript(([t, id]) => { sessionStorage.setItem("freya_splash_seen", "1"); sessionStorage.setItem("ft-cart-seen", "1"); localStorage.setItem("ft-theme", t); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); localStorage.setItem("ft-cart", JSON.stringify({ state: { items: [{ productId: id, qty: 1 }], saved: [], unselected: [], voucher: null }, version: 0 })); }, [theme, KID]);
  return c;
};
const total = async (p) => (await p.locator("text=Pay on delivery").first().locator("xpath=following-sibling::*[1]").textContent())?.replace(/\s+/g, " ").trim();
for (const theme of ["deep", "matte"]) {
  const c = await mk(theme, { width: 1440, height: 900 }); const p = await c.newPage();
  await p.goto(BASE + "/cart", { waitUntil: "networkidle" }); await p.waitForTimeout(2500);
  const summary = p.locator(".dsel").first();
  await summary.scrollIntoViewIfNeeded();
  await p.locator('[aria-label="Delivery area"]').click(); await p.waitForTimeout(400);
  await p.screenshot({ path: OUT + "/cart-picker-open-" + theme + ".png" });
  if (theme === "deep") {
    // keyboard
    ok("trigger aria-expanded=true when open", (await p.locator('[aria-label="Delivery area"]').getAttribute("aria-expanded")) === "true");
    ok("two radio options only", (await p.locator('[role=option]').count()) === 2);
    await p.keyboard.press("ArrowDown"); await p.keyboard.press("Enter"); await p.waitForTimeout(1400);
    const t1 = await total(p); ok("Outside Dhaka total = ৳1,270", /1,270/.test(t1 ?? ""), t1 ?? "");
    ok("panel closed after Enter, expanded=false", (await p.locator('[aria-label="Delivery area"]').getAttribute("aria-expanded")) === "false");
    await p.locator('[aria-label="Delivery area"]').click(); await p.keyboard.press("Escape"); await p.waitForTimeout(200);
    ok("Escape closes", (await p.locator(".dd-panel").count()) === 0);
    await p.locator('[aria-label="Delivery area"]').click(); await p.mouse.click(40, 600); await p.waitForTimeout(200);
    ok("click outside closes", (await p.locator(".dd-panel").count()) === 0);
    await p.locator('[aria-label="Delivery area"]').click(); await p.locator('[role=option]').first().click(); await p.waitForTimeout(1400);
    const t2 = await total(p); ok("Inside Dhaka total = ৳1,210", /1,210/.test(t2 ?? ""), t2 ?? "");
    await p.screenshot({ path: OUT + "/cart-closed-inside-" + theme + ".png" });
    // same choice on checkout
    await p.locator('[aria-label="Delivery area"]').click(); await p.locator('[role=option]').nth(1).click(); await p.waitForTimeout(500);
    await p.goto(BASE + "/checkout", { waitUntil: "networkidle" }); await p.waitForTimeout(2000);
    ok("checkout shows the same choice (Outside Dhaka)", /Outside Dhaka/.test((await p.locator('[aria-label="Delivery area"]').textContent()) ?? ""));
    ok("checkout total = ৳1,270", /1,270/.test((await total(p)) ?? ""));
    await p.screenshot({ path: OUT + "/checkout-closed-" + theme + ".png" });
    await p.locator('[aria-label="Delivery area"]').click(); await p.waitForTimeout(300); await p.screenshot({ path: OUT + "/checkout-open-" + theme + ".png" });
  } else {
    await p.goto(BASE + "/checkout", { waitUntil: "networkidle" }); await p.waitForTimeout(2000); await p.screenshot({ path: OUT + "/checkout-closed-" + theme + ".png" });
  }
  await c.close();
}
// (The mobile bottom sheet comes with Task 3 of the dropdown brief; reduced motion is covered in verify-dropdowns.mjs.)
await b.close(); console.log(res.every(Boolean) ? "ALL PASS" : "SOME FAILED");
