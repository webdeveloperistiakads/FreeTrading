/** Place an order -> thank-you animation -> invoice print-out -> PDF. node scripts/verify-order-flow.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3000"; const OUT = "screenshots/order-flow"; fs.mkdirSync(OUT, { recursive: true });
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log((c ? "PASS" : "FAIL") + "  " + n + (d ? "  (" + d + ")" : "")); };
const b = await chromium.launch();
for (const theme of ["deep", "matte"]) {
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true, recordVideo: { dir: `${OUT}/vid-${theme}`, size: { width: 1280, height: 720 } } });
  await ctx.addInitScript((t) => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-theme", t); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); localStorage.setItem("ft-cart", JSON.stringify({ state: { items: [{ productId: "p4", qty: 1 }], saved: [], unselected: [], voucher: null }, version: 0 })); }, theme);
  const p = await ctx.newPage(); const errs = []; p.on("pageerror", (e) => errs.push(e.message.slice(0, 100)));
  await p.goto(BASE + "/checkout", { waitUntil: "networkidle" }); await p.waitForTimeout(1200);
  await p.getByPlaceholder("e.g. Rafiq Hasan").fill("Rafiq Hasan");
  await p.locator('input[autocomplete="tel-national"]').fill("+8801712345678");
  await p.locator("textarea").fill("House 12, Road 7, Sector 4, Uttara. Near Rajuk College gate, 3rd floor");
  const btn = p.getByRole("button", { name: /Place order/ }).first();
  await btn.click(); await p.waitForTimeout(250);
  ok(theme + ": loading state 'Placing order…'", await p.getByRole("button", { name: /Placing order/ }).first().isVisible());
  await p.waitForURL(/\/order\/success\/FT-/, { timeout: 15000 });
  const t0 = Date.now(); const url = p.url(); const orderId = decodeURIComponent(url.split("/").pop());
  await p.waitForSelector("h1"); 
  for (const [ms, name] of [[500, "a-0.5s"], [1200, "b-1.2s"], [1800, "c-1.8s"], [3200, "d-done"]]) { await p.waitForTimeout(Math.max(0, ms - (Date.now() - t0))); await p.screenshot({ path: `${OUT}/${theme}-thanks-${name}.png` }); }
  ok(theme + ": heading uses real first name", /Thank you, Rafiq!/.test(await p.locator("h1").textContent()));
  ok(theme + ": order id shown", (await p.locator(".os-oid b").textContent()) === orderId, orderId);
  const hist = await p.evaluate(() => history.length);
  ok(theme + ": checkout was replaced, not pushed (history length)", hist <= 2, "history length " + hist);
  await p.reload({ waitUntil: "networkidle" }); await p.waitForTimeout(2300);
  // invoice animation
  await p.locator(".inv-printer").scrollIntoViewIfNeeded(); const s0 = Date.now();
  for (const [ms, name] of [[600, "1-slot"], [1500, "2-sections"], [2700, "3-total"], [3700, "4-signature"], [5200, "5-stamp"]]) { await p.waitForTimeout(Math.max(0, ms - (Date.now() - s0))); await p.screenshot({ path: `${OUT}/${theme}-invoice-${name}.png` }); }
  ok(theme + ": invoice total counted to the real amount", /1,210\.00/.test(await p.locator("[data-grand]").textContent()), await p.locator("[data-grand]").textContent());
  ok(theme + ": invoice number INV-YYYY-NNNNNN", /INV-\d{4}-\d{6}/.test(await p.locator(".inv-meta b").first().textContent()));
  if (theme === "deep") {
    await p.locator(".inv-sheet").screenshot({ path: `${OUT}/invoice-sheet.png` });
    const [dl] = await Promise.all([p.waitForEvent("download", { timeout: 30000 }), p.getByRole("button", { name: "Download PDF" }).click()]);
    const name = dl.suggestedFilename(); await dl.saveAs(`${OUT}/${name}`);
    ok("PDF file name Freya-Invoice-INV-YYYY-NNNNNN.pdf", /^Freya-Invoice-INV-\d{4}-\d{6}\.pdf$/.test(name), name);
    ok("PDF is a real PDF with size > 5KB", fs.readFileSync(`${OUT}/${name}`).subarray(0, 5).toString() === "%PDF-" && fs.statSync(`${OUT}/${name}`).size > 5000, fs.statSync(`${OUT}/${name}`).size + " bytes");
    // print preview
    await p.emulateMedia({ media: "print" }); await p.evaluate(() => { document.documentElement.classList.add("inv-printing"); const d = document.createElement("div"); d.id = "inv-print-root"; d.innerHTML = document.querySelector(".inv-sheet").outerHTML; document.body.appendChild(d); });
    await p.pdf({ path: `${OUT}/print-preview.pdf`, format: "A4", printBackground: true }); await p.emulateMedia({ media: "screen" });
  }
  ok(theme + ": no page errors", errs.length === 0, errs.join(" | ")); await ctx.close();
  const vids = fs.readdirSync(`${OUT}/vid-${theme}`).map((f) => [f, fs.statSync(`${OUT}/vid-${theme}/${f}`).size]).sort((a, b) => b[1] - a[1]); fs.renameSync(`${OUT}/vid-${theme}/${vids[0][0]}`, `${OUT}/place-order-${theme}.webm`); fs.rmSync(`${OUT}/vid-${theme}`, { recursive: true, force: true });
}
{ const ctx = await b.newContext(); const p = await ctx.newPage(); const r = await p.goto(BASE + "/order/success/FT-000000-0000", { waitUntil: "networkidle" }); await p.waitForTimeout(1500);
  ok("unknown order id shows the 404 page", await p.getByText("delivery map").isVisible(), "http " + r?.status()); }
await b.close(); console.log(res.every(Boolean) ? "ALL PASS" : "SOME FAILED");
