/** Shared by the real-API Seller Center walkthrough scripts. Development only. */
import { chromium } from "@playwright/test";
import { execFileSync } from "node:child_process";
import fs from "node:fs";

export const WEB = process.env.WEB ?? "http://localhost:3000";
export const API = process.env.API ?? "http://localhost:8010/api/v1";
export const OUT = "../docs/seller-center/real";
export const PHONE = "+8801711000001";
fs.mkdirSync(OUT, { recursive: true });

const py = (...args) => execFileSync("uv", ["run", "python", "../frontend/scripts/seller-real-login.py", ...args], { cwd: "../backend", env: { ...process.env, PYTHONPATH: "." } });

export async function signIn(ctx) {
  py("clear");
  const jar = ctx.request;
  const csrf = (await (await jar.get(`${API}/auth/csrf`)).json()).csrf_token;
  const h = { "X-CSRF-Token": csrf };
  const r1 = await jar.post(`${API}/auth/otp/request`, { data: { phone: PHONE, purpose: "login" }, headers: h });
  if (!r1.ok()) throw new Error("otp request " + r1.status() + " " + (await r1.text()));
  py(PHONE, "login");
  const r2 = await jar.post(`${API}/auth/otp/verify`, { data: { phone: PHONE, code: "123456", purpose: "login", remember_me: true }, headers: h });
  if (!r2.ok()) throw new Error("otp verify " + r2.status() + " " + (await r2.text()));
  return (await r2.json()).user;
}

export async function open(browser, { width = 1280, height = 900, theme = "light" } = {}) {
  const ctx = await browser.newContext({ viewport: { width, height }, reducedMotion: "no-preference", acceptDownloads: true });
  await ctx.addInitScript((t) => {
    sessionStorage.setItem("freya_splash_seen", "1");
    localStorage.setItem("freya-theme", t);
  }, theme);
  const user = await signIn(ctx);
  const page = await ctx.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push("pageerror: " + e.message.slice(0, 200)));
  page.on("console", (m) => { if (m.type() === "error") problems.push("console: " + m.text().slice(0, 200)); });
  page.on("response", (r) => { if (r.url().startsWith(API) && r.status() >= 400) problems.push(`${r.status()} ${r.request().method()} ${r.url().replace(API, "")}`); });
  return { ctx, page, user, problems };
}
export { chromium };
