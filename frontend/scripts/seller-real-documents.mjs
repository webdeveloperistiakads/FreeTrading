/**
 * Real API check of the payout statement, the return number on money movements and the packing
 * slip. Development only: the backend must run with DEV_FIXED_OTP=123456 and the demo seller
 * (scripts.seed_seller_demo). It receives the demo shop's open return, so money moves in the
 * development database.
 *
 *   node scripts/seller-real-documents.mjs <folder for the downloaded PDFs>
 */
import { chromium } from "@playwright/test";
import fs from "node:fs";

const WEB = "http://localhost:3000";
const API = "http://localhost:8010/api/v1";
const OUT = "../docs/seller-center/real";
const PHONE = "+8801711000001";
const files = process.argv[2];
if (!files) throw new Error("give a folder for the PDFs");
fs.mkdirSync(files, { recursive: true });

const browser = await chromium.launch();
const say = (...a) => console.log(...a);
const hide = "nextjs-portal, [data-nextjs-dev-tools-button], #__next-build-watcher { display: none !important; }";

async function signIn() {
  const ctx = await browser.newContext();
  const csrf = (await (await ctx.request.get(`${API}/auth/csrf`)).json()).csrf_token;
  const headers = { "X-CSRF-Token": csrf };
  for (const [path, data] of [
    ["otp/request", { phone: PHONE, purpose: "login" }],
    ["otp/verify", { phone: PHONE, code: "123456", purpose: "login", remember_me: true }],
  ]) {
    const r = await ctx.request.post(`${API}/auth/${path}`, { data, headers });
    if (!r.ok()) throw new Error(`${path} ${r.status()} ${await r.text()}`);
  }
  const state = await ctx.storageState();
  await ctx.close();
  return state;
}

const state = await signIn();
const problems = [];

async function open(width, theme) {
  // the same login for every picture: later contexts take the newest cookies
  const ctx = await browser.newContext({ storageState: open.state ?? state, viewport: { width, height: width === 360 ? 780 : 900 }, acceptDownloads: true });
  await ctx.addInitScript((t) => {
    sessionStorage.setItem("freya_splash_seen", "1");
    localStorage.setItem("freya-theme", t);
  }, theme);
  const page = await ctx.newPage();
  page.on("pageerror", (e) => problems.push("pageerror: " + e.message.slice(0, 200)));
  page.on("response", (r) => { if (r.url().startsWith(API) && r.status() >= 400) problems.push(`${r.status()} ${r.request().method()} ${r.url().replace(API, "")}`); });
  const go = async (path, ready) => {
    await page.goto(WEB + path, { waitUntil: "networkidle", timeout: 90000 });
    await page.waitForSelector(ready, { timeout: 60000 });
    await page.waitForTimeout(900);
  };
  const close = async () => { open.state = await ctx.storageState(); await ctx.close(); };
  return { page, go, close };
}

async function download(page, click, name) {
  const [file] = await Promise.all([page.waitForEvent("download", { timeout: 90000 }), click()]);
  const path = `${files}/${name}`;
  await file.saveAs(path);
  const bytes = fs.readFileSync(path);
  say(name, "suggested", file.suggestedFilename(), bytes.length, "bytes", bytes.subarray(0, 5).toString());
}

/* ---- 1. the open return is received, so its refund moves money */
{
  const { page, go, close } = await open(1280, "light");
  await go("/seller/returns", "tbody tr");
  await page.locator("tbody tr").first().click();
  const dialog = page.getByRole("dialog");
  await dialog.waitFor();
  await page.waitForTimeout(1200);
  for (const wanted of [/approve/i, /received/i]) {
    const button = dialog.getByRole("button", { name: wanted }).first();
    if (await button.count()) {
      await button.click();
      await page.waitForTimeout(1200);
      const confirm = page.getByRole("button", { name: /^(yes|confirm|approve return|mark as received)/i }).last();
      if (await confirm.count() && await confirm.isEnabled().catch(() => false)) await confirm.click().catch(() => undefined);
      await page.waitForTimeout(2000);
    }
  }
  say("return drawer:", (await dialog.innerText()).replace(/\s+/g, " ").slice(0, 700));
  say("buttons:", await dialog.getByRole("button").allInnerTexts());
  await close();
}

/* ---- 2. payouts: the return number and the statement */
{
  const { page, go, close } = await open(1280, "light");
  await go("/seller/payouts", "[data-tile]");
  say("movement rows with a return:", await page.locator("tr", { has: page.locator("[data-return]") }).allInnerTexts());
  say("statement links:", await page.getByRole("button", { name: /Statement PDF/ }).count());
  await download(page, () => page.getByRole("button", { name: /Statement PDF/ }).first().click(), "statement.pdf");
  await close();
}

/* ---- 3. the packing slip, of an order still to pack and of a shipped one */
{
  const { page, go, close } = await open(1280, "light");
  for (const text of ["Packed", "Shipped"]) {
    await go("/seller/orders", "tbody tr[data-row]");
    await page.locator("tbody tr[data-row]", { has: page.locator("td[data-label=Status]", { hasText: new RegExp(`^\\s*${text}\\s*$`) }) }).first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByRole("button", { name: "Packing slip" }).waitFor();
    say(text, "buttons:", (await dialog.getByRole("button").allInnerTexts()).filter(Boolean));
    await download(page, () => dialog.getByRole("button", { name: "Packing slip" }).click(), `slip-${text.toLowerCase()}.pdf`);
    if (await dialog.getByRole("button", { name: "Courier label" }).count()) {
      await download(page, () => dialog.getByRole("button", { name: "Courier label" }).click(), `label-${text.toLowerCase()}.pdf`);
    }
    await page.keyboard.press("Escape");
  }
  await close();
}

/* ---- 4. pictures and layout, 1280 and 360, light and dark */
let findings = 0;
for (const width of [1280, 360]) for (const theme of ["light", "dark"]) {
  const { page, go, close } = await open(width, theme);
  const shot = async (name, options = {}) => {
    await page.addStyleTag({ content: hide });
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${OUT}/${name}-${width}-${theme}.jpg`, type: "jpeg", quality: 82, ...options });
  };
  const check = async (name, selector) => {
    const result = await page.evaluate((s) => {
      const w = document.documentElement.clientWidth;
      return {
        overflow: document.documentElement.scrollWidth > w + 1,
        small: [...document.querySelectorAll(s)].map((e) => e.getBoundingClientRect()).filter((r) => r.height < 39.5 || r.right > w + 1).map((r) => `${Math.round(r.width)}x${Math.round(r.height)} right ${Math.round(r.right)}`),
      };
    }, selector);
    if (result.overflow || result.small.length) { findings++; say(width, theme, name, JSON.stringify(result)); }
  };
  await go("/seller/payouts", "[data-tile]");
  await check("payouts", "td[data-label=Statement] button");
  await shot("payouts", { fullPage: true });
  for (const [name, text] of [["packed", "Packed"], ["shipped", "Shipped"]]) {
    await go("/seller/orders", "tbody tr[data-row]");
    await page.locator("tbody tr[data-row]", { has: page.locator("td[data-label=Status]", { hasText: new RegExp(`^\\s*${text}\\s*$`) }) }).first().click();
    const dialog = page.getByRole("dialog");
    const slip = dialog.getByRole("button", { name: "Packing slip" });
    await slip.waitFor();
    await page.waitForTimeout(900);
    await slip.scrollIntoViewIfNeeded();
    await check(`drawer ${name}`, "[role=dialog] button.liquid-btn");
    await shot(`order-drawer-${name}`);
  }
  await close();
}
say("layout findings:", findings);
say("problems:", problems);
await browser.close();
