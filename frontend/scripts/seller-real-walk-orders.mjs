/** Real API walk: orders. Changes data in the development database (confirms, packs, books). */
import { chromium, open, WEB } from "./seller-real-lib.mjs";
const b = await chromium.launch();
const { page, ctx, problems } = await open(b, { width: 1280, theme: "light" });
await ctx.grantPermissions(["clipboard-read", "clipboard-write"]);
const say = (...a) => console.log(...a);
const rows = () => page.locator("tbody tr[data-row]");
const pillOf = async (tr) => (await tr.locator("td[data-label=Status]").innerText()).trim();
await page.goto(WEB + "/seller/orders", { waitUntil: "networkidle" });
await page.waitForSelector("tbody tr[data-row]");
for (const f of ["All", "New", "To pack", "Shipped", "Delivered"]) {
  await page.getByRole("button", { name: f, exact: true }).click();
  const n = await rows().count();
  const pills = new Set(); for (let i = 0; i < n; i++) pills.add(await pillOf(rows().nth(i)));
  say("filter", f, n, [...pills].join(","));
}
await page.getByRole("button", { name: "All", exact: true }).click();
const search = page.getByRole("searchbox", { name: "Search orders" }).or(page.getByLabel("Search orders"));
for (const q of ["Tanvir", "1052", "zzzz"]) { await search.fill(q); await page.waitForTimeout(200); say("search", q, await rows().count(), (await page.locator("main").innerText()).includes("No orders match")); }
await search.fill("");
// ---- drawer on a New order
const newRow = rows().filter({ hasText: "New" }).first();
const number = (await newRow.getAttribute("data-row"));
await newRow.click();
const dlg = page.getByRole("dialog");
await dlg.waitFor(); await page.waitForTimeout(800);
say("dialog name", await dlg.getAttribute("aria-labelledby") !== null, (await dlg.innerText()).replace(/\s+/g, " ").slice(0, 900));
await page.screenshot({ path: "../docs/seller-center/real/_explore/drawer-new.png" });
say("phone shown:", await dlg.locator("[data-phone]").innerText());
for (let i = 0; i < 25; i++) await page.keyboard.press("Tab");
say("focus inside dialog after 25 tabs:", await page.evaluate(() => !!document.activeElement.closest('[role=dialog]')));
await page.keyboard.press("Escape"); await page.waitForTimeout(400); say("escape closes:", (await page.getByRole("dialog").count()) === 0);
await newRow.click(); await dlg.waitFor(); await page.mouse.click(60, 400); await page.waitForTimeout(400); say("outside click closes:", (await page.getByRole("dialog").count()) === 0);
await newRow.click(); await dlg.waitFor(); await page.getByRole("button", { name: "Close" }).click(); await page.waitForTimeout(400); say("X closes:", (await page.getByRole("dialog").count()) === 0);
const badgeBefore = await page.locator("nav a[href='/seller/orders']").innerText();
// ---- confirm
await rows().filter({ hasText: number }).click(); await dlg.waitFor();
await dlg.getByRole("button", { name: "Confirm order" }).click(); await page.waitForTimeout(1500);
say("after confirm text:", (await dlg.innerText()).replace(/\s+/g, " ").slice(0, 200));
say("toast:", await page.getByText("Order confirmed").count());
say("badge", badgeBefore.replace(/\s+/g, " "), "->", (await page.locator("nav a[href='/seller/orders']").innerText()).replace(/\s+/g, " "));
await page.screenshot({ path: "../docs/seller-center/real/_explore/drawer-confirmed.png" });
await dlg.getByRole("button", { name: "Mark as packed" }).click(); await page.waitForTimeout(1500);
say("after pack:", (await dlg.innerText()).replace(/\s+/g, " ").slice(0, 400));
say("phone now:", await dlg.locator("[data-phone]").innerText());
// ---- book courier
await dlg.getByRole("button", { name: "Book courier pickup" }).click(); await page.waitForTimeout(4500);
say("after book:", (await dlg.innerText()).replace(/\s+/g, " ").slice(0, 700));
say("book problems", problems.splice(0));
await page.screenshot({ path: "../docs/seller-center/real/_explore/drawer-booked.png" });
// slip on this booked one (has label?)
const dl = page.waitForEvent("download", { timeout: 6000 }).catch(() => null);
await dlg.getByRole("button", { name: "Packing slip" }).click(); const got = await dl; say("slip download:", got ? got.suggestedFilename() : "none", problems.splice(0));
await page.keyboard.press("Escape");
// ---- shipped: copy tracking
const shipped = rows().filter({ hasText: "Shipped" }).first(); await shipped.click(); await dlg.waitFor(); await page.waitForTimeout(600);
say("shipped drawer:", (await dlg.innerText()).replace(/\s+/g, " ").slice(0, 700));
await dlg.getByRole("button", { name: /Copy tracking/ }).click(); await page.waitForTimeout(400);
say("clipboard:", await page.evaluate(() => navigator.clipboard.readText()), "toast:", await page.getByText("Tracking code copied").count());
await page.screenshot({ path: "../docs/seller-center/real/_explore/drawer-shipped.png" });
// ---- slip without label: a New order
await page.keyboard.press("Escape");
const n2 = rows().filter({ hasText: "New" }).first(); await n2.click(); await dlg.waitFor();
await page.evaluate(() => { window.__print = 0; window.print = () => { window.__print++; }; });
await dlg.getByRole("button", { name: "Packing slip" }).click(); await page.waitForTimeout(500);
say("print called:", await page.evaluate(() => window.__print), "slip text:", (await page.locator(".sc-slip").innerText()).replace(/\s+/g, " ").slice(0, 300));
// ---- cannot fulfil
await dlg.getByRole("button", { name: "Cannot fulfil" }).click(); await dlg.getByLabel(/Reason/).fill("out of stock today");
await dlg.getByRole("button", { name: "Cancel the order" }).click(); await page.waitForTimeout(1500);
say("cancelled:", (await dlg.innerText()).replace(/\s+/g, " ").slice(0, 300), "toast", await page.getByText("Order cancelled").count());
say("ALL problems", problems);
await b.close();
