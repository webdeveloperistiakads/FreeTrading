/** Real API walk: dashboard links, payouts, returns. Approves one return in the development database. */
import { chromium, open, WEB } from "./seller-real-lib.mjs";
const b = await chromium.launch();
const { page, problems } = await open(b, { width: 1280, theme: "light" });
const say = (...a) => console.log(...a);
const text = async (sel = "main") => (await page.locator(sel).innerText()).replace(/\s+/g, " ");
// dashboard attention rows open the matching screen
await page.goto(WEB + "/seller", { waitUntil: "networkidle" }); await page.waitForTimeout(1200);
const rows = await page.locator("section, div").filter({ hasText: "Needs your attention" }).last().locator("a").all();
say("attention links:", await Promise.all(rows.map((a) => a.getAttribute("href"))));
say("dashboard tiles:", await page.locator("[data-tile]").evaluateAll((els) => els.map((e) => e.getAttribute("data-tile") + "=" + e.innerText.replace(/\s+/g, " "))));
// payouts
await page.goto(WEB + "/seller/payouts", { waitUntil: "networkidle" }); await page.waitForTimeout(1200);
say("payout tiles:", await page.locator("[data-tile]").evaluateAll((els) => els.map((e) => e.getAttribute("data-tile") + "=" + e.innerText.replace(/\s+/g, " "))));
// returns drawer
await page.goto(WEB + "/seller/returns", { waitUntil: "networkidle" }); await page.waitForTimeout(1000);
say("returns rows:", await page.locator("tbody tr").count());
await page.locator("tbody tr").first().click(); const dlg = page.getByRole("dialog"); await dlg.waitFor(); await page.waitForTimeout(800);
say("return drawer:", (await dlg.innerText()).replace(/\s+/g, " "));
await page.screenshot({ path: "../docs/seller-center/real/_explore/return-drawer.png" });
say("buttons:", await dlg.getByRole("button").allInnerTexts());
await dlg.getByRole("button", { name: /Approve/ }).first().click(); await page.waitForTimeout(2000);
say("after approve:", (await dlg.innerText()).replace(/\s+/g, " ").slice(0, 600), "buttons:", await dlg.getByRole("button").allInnerTexts());
say("problems", problems);
await b.close();
