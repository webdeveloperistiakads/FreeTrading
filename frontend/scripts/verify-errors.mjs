import { chromium } from "@playwright/test";
const BASE = "http://localhost:3000", MAINT = "http://localhost:3300";
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log(`${c ? "PASS" : "FAIL"}  ${n}${d ? "  (" + d + ")" : ""}`); };
const b = await chromium.launch();
const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
await ctx.addInitScript(() => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-theme", "deep"); });
const p = await ctx.newPage();
let r = await p.goto(BASE + "/this-does-not-exist"); ok("404 status", r.status() === 404, String(r.status()));
ok("404 noindex + title", (await p.locator('meta[name="robots"]').first().getAttribute("content"))?.includes("noindex") && /Page not found/.test(await p.title()), await p.title());
r = await p.goto(BASE + "/p/argan-hair-oil-200-ml"); ok("410 status", r.status() === 410, String(r.status()));
r = await p.goto(BASE + "/c/beuty"); await p.waitForTimeout(1500);
ok('"Did you mean" suggestion', (await p.locator(".er-hint a").count()) > 0, await p.locator(".er-hint a").first().textContent().catch(() => "none"));
// 500
await p.goto(BASE + "/dev/crash", { waitUntil: "networkidle" }); await p.waitForTimeout(1500);
ok("Crash shows 500 page", await p.getByText("A hiccup at our").isVisible());
const ref = await p.locator(".er-ref code").textContent(); ok("Error reference FT-XXXXX", /^FT-[0-9A-Z]{5}$/.test(ref ?? ""), ref ?? "");
await ctx.grantPermissions(["clipboard-read", "clipboard-write"]).catch(() => {});
await p.getByRole("button", { name: "Copy error reference" }).click(); ok("Copy shows 'Copied'", await p.getByText("Copied").isVisible());
await p.getByRole("button", { name: "Try again" }).click(); await p.waitForTimeout(2000);
ok("Try again re-runs the page (crashes again as expected)", await p.getByText("A hiccup at our").isVisible());
// offline
await p.goto(BASE + "/", { waitUntil: "networkidle" }); await p.waitForTimeout(800);
await ctx.setOffline(true); await p.evaluate(() => window.dispatchEvent(new Event("offline"))); await p.waitForTimeout(800);
ok("Offline shows offline page", await p.getByText("You’re").first().isVisible() && await p.getByText("offline", { exact: false }).first().isVisible());
let reloaded = false; p.on("load", () => (reloaded = true));
await ctx.setOffline(false); await p.evaluate(() => window.dispatchEvent(new Event("online"))); await p.waitForTimeout(3000);
ok("Back online reloads the page", reloaded);
// reduced motion
const rc = await b.newContext({ reducedMotion: "reduce", viewport: { width: 1440, height: 900 } });
const rp = await rc.newPage(); await rp.goto(BASE + "/this-does-not-exist"); await rp.waitForTimeout(500);
const anim = await rp.evaluate(() => [...document.querySelectorAll(".er *")].filter((e) => { const s = getComputedStyle(e); return s.animationName !== "none" && s.animationDuration !== "0s"; }).length);
const op = await rp.evaluate(() => getComputedStyle(document.querySelector(".er h1")).opacity);
ok("Reduced motion: no running animations, content visible", anim === 0 && op === "1", `${anim} animated, h1 opacity ${op}`);
// maintenance
const mp = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
r = await mp.goto(MAINT + "/", { waitUntil: "networkidle" }); await mp.waitForTimeout(2500);
ok("Maintenance: status 503 + Retry-After", r.status() === 503 && Number(r.headers()["retry-after"]) > 0, `${r.status()} retry-after ${r.headers()["retry-after"]}`);
r = await mp.goto(MAINT + "/c/beauty"); ok("Maintenance covers every URL", r.status() === 503);
await mp.waitForTimeout(2000);
const t1 = await mp.locator(".er-countdown b").nth(2).textContent(); await mp.waitForTimeout(2100); const t2 = await mp.locator(".er-countdown b").nth(2).textContent();
ok("Countdown ticks", t1 !== t2, `${t1} -> ${t2}`);
await mp.screenshot({ path: "screenshots/errors/maintenance-503-live.png" });
await b.close(); console.log(res.every(Boolean) ? "ALL PASS" : "SOME FAILED");
