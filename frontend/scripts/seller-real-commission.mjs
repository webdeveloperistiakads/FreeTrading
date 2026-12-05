/**
 * Real API check that every commission the demo seller sees is the flat rate: dashboard, Add
 * product, Payouts (and its statement), the shop's pricing screen and the public seller pages.
 * Development only: the backend must run with DEV_FIXED_OTP=123456 and the demo seller
 * (scripts.seed_seller_demo). Reads only; nothing is saved.
 *
 *   node scripts/seller-real-commission.mjs <folder for the downloaded statement>
 */
import { chromium } from "@playwright/test";
import fs from "node:fs";

const WEB = "http://localhost:3000";
const API = "http://localhost:8010/api/v1";
const OUT = "../docs/seller-center/real";
const PHONE = "+8801711000001";
const files = process.argv[2];
if (!files) throw new Error("give a folder for the PDF");
fs.mkdirSync(files, { recursive: true });

const browser = await chromium.launch();
const say = (...a) => console.log(...a);
const hide = "nextjs-portal, [data-nextjs-dev-tools-button], #__next-build-watcher { display: none !important; }";
const problems = [];

const first = await browser.newContext();
const csrf = (await (await first.request.get(`${API}/auth/csrf`)).json()).csrf_token;
for (const [path, data] of [
  ["otp/request", { phone: PHONE, purpose: "login" }],
  ["otp/verify", { phone: PHONE, code: "123456", purpose: "login", remember_me: true }],
]) {
  const r = await first.request.post(`${API}/auth/${path}`, { data, headers: { "X-CSRF-Token": csrf } });
  if (!r.ok()) throw new Error(`${path} ${r.status()} ${await r.text()}`);
}
let state = await first.storageState();
await first.close();

/** Every line of the page that speaks of commission, a plan or a percentage. */
const said = async (page) =>
  (await page.locator("body").innerText()).split("\n").map((l) => l.trim()).filter((l) => /commission|%|\bplan|monthly fee/i.test(l));

for (const width of [1280, 360]) for (const theme of ["light", "dark"]) {
  const ctx = await browser.newContext({ storageState: state, viewport: { width, height: width === 360 ? 780 : 900 }, acceptDownloads: true });
  await ctx.addInitScript((t) => {
    sessionStorage.setItem("freya_splash_seen", "1");
    localStorage.setItem("freya-theme", t);
  }, theme);
  const page = await ctx.newPage();
  page.on("pageerror", (e) => problems.push("pageerror: " + e.message.slice(0, 200)));
  page.on("response", (r) => { if (r.url().startsWith(API) && r.status() >= 400) problems.push(`${r.status()} ${r.request().method()} ${r.url().replace(API, "")}`); });
  const report = width === 1280 && theme === "light";
  const visit = async (name, path, ready, act) => {
    await page.goto(WEB + path, { waitUntil: "networkidle", timeout: 120000 });
    await page.waitForSelector(ready, { timeout: 90000 });
    await page.waitForTimeout(900);
    if (act) await act();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1);
    if (overflow) problems.push(`${width} ${theme} ${name}: sideways scroll`);
    if (report) say(`--- ${name}:`, [...new Set(await said(page))]);
    await page.addStyleTag({ content: hide });
    // sections that appear on scroll are brought in before a whole-page picture
    for (let y = 0; y < 6000; y += 500) { await page.mouse.wheel(0, 500); await page.waitForTimeout(60); }
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(700);
    await page.screenshot({ path: `${OUT}/${name}-${width}-${theme}.jpg`, type: "jpeg", quality: 82, fullPage: true });
  };

  await visit("dashboard", "/seller", "[data-tile]");
  await visit("product-add", "/seller/products/new", "[data-earn=commission]", async () => {
    await page.getByLabel(/^Price \(Tk\)/).first().fill("1000");
    await page.waitForTimeout(500);
    if (report) say("earnings card for Tk 1000:", await page.locator("[data-earn]").allInnerTexts());
  });
  await visit("payouts", "/seller/payouts", "[data-tile]", async () => {
    if (!report) return;
    const rows = await page.locator("tr", { has: page.locator("td[data-label=Amount]") }).allInnerTexts();
    const sums = {};
    for (const row of rows) {
      const order = row.match(/FT-\d{6}-\d{4}-[A-Z]+/)?.[0];
      const kind = row.includes("Freya commission") ? "commission" : /\bSale\b/.test(row) ? "sale" : null;
      if (order && kind) (sums[order] ??= {})[kind] = Math.abs(Number(row.split("\t").at(-1).replace(/[^\d.-]/g, "")));
    }
    const pairs = Object.entries(sums).filter(([, s]) => s.sale && s.commission);
    say("orders checked:", pairs.length, "not 10%:", pairs.filter(([, s]) => Math.abs(s.commission - s.sale / 10) > 0.005));
    const [file] = await Promise.all([page.waitForEvent("download", { timeout: 90000 }), page.getByRole("button", { name: /Statement PDF/ }).first().click()]);
    await file.saveAs(`${files}/statement-flat.pdf`);
  });
  await visit("shop-pricing", "/seller/my-plan", "main h2, main h1");
  await visit("pricing", "/seller/plans", "h1");
  await visit("sell", "/sell", "h1");
  if (report) {
    await visit("seller-policy", "/seller/policy", "h1");
    await page.goto(WEB + "/seller/shop", { waitUntil: "networkidle" });
    await page.waitForTimeout(1500);
    say("--- shop profile:", [...new Set(await said(page))]);
    say("plan link in the menu:", await page.locator('a[href="/seller/my-plan"]').count());
    await page.goto(WEB + "/", { waitUntil: "networkidle" });
    say("--- home:", [...new Set((await said(page)).filter((l) => /commission|plan/i.test(l)))]);
  }
  state = await ctx.storageState();
  await ctx.close();
}
say("problems:", problems);
await browser.close();
