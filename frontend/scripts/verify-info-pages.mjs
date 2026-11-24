/** Footer pages + page loaders. node scripts/verify-info-pages.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3200"; const OUT = "screenshots/info"; fs.mkdirSync(OUT, { recursive: true });
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log((c ? "PASS" : "FAIL") + "  " + n + (d ? "  (" + d + ")" : "")); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch();
const noWebdriver = () => Object.defineProperty(navigator, "webdriver", { get: () => false });
const VARS = ["help", "howto", "track", "returns", "contact", "about", "terms", "privacy", "refund", "ship", "sell", "login", "plans", "spolicy"];
const PAGES = [["help", "/help"], ["howto", "/how-to-buy"], ["track", "/track-order"], ["returns", "/returns"], ["contact", "/contact"], ["about", "/about"], ["terms", "/terms"], ["privacy", "/privacy"], ["refund", "/refund-policy"], ["ship", "/shipping-policy"], ["sell", "/sell"], ["login", "/seller/login"], ["plans", "/seller/plans"], ["spolicy", "/seller/policy"]];
const quiet = () => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); };
const seenAll = () => { for (const v of ["help", "howto", "track", "returns", "contact", "about", "terms", "privacy", "refund", "ship", "sell", "login", "plans", "spolicy"]) sessionStorage.setItem("freya_pl_" + v, "1"); };

/* 1 + 2: every page, both themes, console clean */
{
  const errors = [];
  for (const theme of ["deep", "matte"]) {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 800 } });
    await ctx.addInitScript(noWebdriver); await ctx.addInitScript(quiet); await ctx.addInitScript(seenAll);
    await ctx.addInitScript((t) => localStorage.setItem("ft-theme", t), theme);
    const p = await ctx.newPage();
    p.on("console", (m) => { if (m.type() === "error") errors.push(`${p.url()} ${m.text().slice(0, 140)}`); });
    p.on("pageerror", (e) => errors.push(`${p.url()} PAGEERROR ${e.message.slice(0, 140)}`));
    for (const [v, path] of PAGES) {
      const r = await p.goto(BASE + path, { waitUntil: "networkidle" });
      await wait(700);
      ok(`${theme} ${path} opens (200, one h1)`, r.status() === 200 && (await p.locator("h1").count()) === 1, String(r.status()));
      await p.screenshot({ path: `${OUT}/${v}-${theme}.png`, fullPage: true });
    }
    await ctx.close();
  }
  ok("no console errors across all pages and themes", errors.length === 0, errors.slice(0, 5).join(" | "));
  // mobile
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true });
  await ctx.addInitScript(noWebdriver); await ctx.addInitScript(quiet); await ctx.addInitScript(seenAll);
  const p = await ctx.newPage();
  for (const [v, path] of PAGES) {
    await p.goto(BASE + path, { waitUntil: "networkidle" }); await wait(500);
    const over = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    ok(`390px ${path}: no horizontal overflow`, over <= 1, "overflow " + over);
    if (["help", "track", "plans", "login"].includes(v)) await p.screenshot({ path: `${OUT}/mobile-${v}.png`, fullPage: true });
  }
  await ctx.close();
}

/* 3: loaders */
{
  const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir: `${OUT}/vid`, size: { width: 1280, height: 720 } } });
  await ctx.addInitScript(noWebdriver); await ctx.addInitScript(quiet);
  const p = await ctx.newPage();
  await p.goto(BASE + "/help", { waitUntil: "domcontentloaded" });
  const first = await p.evaluate(() => [document.documentElement.getAttribute("data-pl"), getComputedStyle(document.getElementById("page-loader")).display, document.getElementById("page-loader").getAttribute("aria-label")]);
  ok("direct visit: loader on the first frame", first[0] === "help" && first[1] === "flex", JSON.stringify(first));
  await p.waitForSelector("#page-loader", { state: "detached", timeout: 6000 });
  ok("direct visit: flag saved, scroll restored", await p.evaluate(() => sessionStorage.getItem("freya_pl_help") === "1" && !document.documentElement.hasAttribute("data-pl")));
  await p.reload({ waitUntil: "domcontentloaded" }); await wait(300);
  ok("reload: loader does not repeat", await p.evaluate(() => !document.getElementById("page-loader") && !document.documentElement.hasAttribute("data-pl")));
  // footer click-through, each once
  const seen = [];
  for (const [v, path] of PAGES.filter(([v]) => v !== "help")) {
    await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    const link = p.locator(`footer a[href="${path}"]`).first();
    await link.click();
    await p.waitForSelector("#page-loader", { timeout: 1500 }).catch(() => {});
    const lab = await p.evaluate(() => document.getElementById("page-loader")?.getAttribute("aria-label") ?? null);
    seen.push([v, lab]);
    if (v === "track") await p.screenshot({ path: `${OUT}/loader-track.png` });
    await p.waitForSelector("#page-loader", { state: "detached", timeout: 6000 }).catch(() => {});
    await wait(250);
  }
  for (const [v, lab] of seen) ok(`footer click → loader for ${v}`, !!lab && lab.startsWith("Loading "), String(lab));
  // second round: no loaders
  let repeats = 0;
  for (const [, path] of PAGES.slice(1, 5)) { await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); await p.locator(`footer a[href="${path}"]`).first().click(); await wait(400); if (await p.evaluate(() => !!document.getElementById("page-loader"))) repeats++; }
  ok("second visits show no loader", repeats === 0, String(repeats));
  await ctx.close();
  const f = fs.readdirSync(`${OUT}/vid`).map((n) => [n, fs.statSync(`${OUT}/vid/${n}`).size]).sort((a, c) => c[1] - a[1])[0]; fs.renameSync(`${OUT}/vid/${f[0]}`, `${OUT}/footer-click-through.webm`); fs.rmSync(`${OUT}/vid`, { recursive: true, force: true });
}
{ // each loader frame (screenshot at ~1s) for visual review
  for (const [v, path] of PAGES) {
    const ctx = await b.newContext({ viewport: { width: 900, height: 520 } }); await ctx.addInitScript(noWebdriver); await ctx.addInitScript(quiet);
    const p = await ctx.newPage(); await p.goto(BASE + path, { waitUntil: "domcontentloaded" }); await wait(1050);
    await p.screenshot({ path: `${OUT}/loader-${v}.png` }); await ctx.close();
  }
  ok("loader frames captured for all 14", true);
}
{ // click skips; reduced motion short
  const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, reducedMotion: "reduce" }); await ctx.addInitScript(noWebdriver); await ctx.addInitScript(quiet);
  const p = await ctx.newPage(); const t0 = Date.now(); await p.goto(BASE + "/terms", { waitUntil: "domcontentloaded" });
  await p.waitForSelector("#page-loader", { state: "detached", timeout: 4000 }); const took = Date.now() - t0;
  ok("reduced motion: loader leaves quickly (static)", took < 2200, took + "ms incl. load");
  const anim = await ctx.newPage(); await anim.addInitScript(noWebdriver); await anim.addInitScript(() => sessionStorage.setItem("freya_splash_seen", "1"));
  await anim.goto(BASE + "/returns", { waitUntil: "domcontentloaded" });
  ok("reduced motion: no running animation on the icon", await anim.evaluate(() => [...document.querySelectorAll("#page-loader .pls *")].every((e) => getComputedStyle(e).animationName === "none")));
  await ctx.close();
  const c2 = await b.newContext({ viewport: { width: 1280, height: 720 } }); await c2.addInitScript(noWebdriver); await c2.addInitScript(quiet);
  const q = await c2.newPage(); await q.goto(BASE + "/sell", { waitUntil: "domcontentloaded" }); await wait(300); await q.mouse.click(600, 400);
  await q.waitForSelector("#page-loader", { state: "detached", timeout: 1800 }).then(() => ok("click skips the loader", true), () => ok("click skips the loader", false));
  await c2.close();
}

/* 4: functional */
const ctx = await b.newContext({ viewport: { width: 1280, height: 800 } }); await ctx.addInitScript(noWebdriver); await ctx.addInitScript(quiet); await ctx.addInitScript(seenAll);
const p = await ctx.newPage();
{ // track
  await p.goto(BASE + "/track-order", { waitUntil: "networkidle" });
  await p.fill('input[placeholder="01XXXXXXXXX"]', "01712345678"); await p.fill('input[placeholder="FT-24A7K9"]', "FT-24A7K9"); await p.click('button:has-text("Track order")');
  await p.waitForSelector("text=Out for delivery"); ok("track: valid ID shows the timeline", (await p.locator("ol li").count()) >= 5);
  await p.screenshot({ path: `${OUT}/track-result.png`, fullPage: true });
  await p.fill('input[placeholder="FT-24A7K9"]', "FT-ZZZZZZ"); await p.click('button:has-text("Track order")');
  await p.waitForSelector("text=We could not find that order"); ok("track: wrong ID shows not-found", true);
  await p.fill('input[placeholder="01XXXXXXXXX"]', "123"); await p.click('button:has-text("Track order")');
  ok("track: bad phone validated", await p.locator("text=Enter a valid mobile number").count() > 0);
  await p.goto(BASE + "/track-order?id=FT-24A7K9&phone=01712345678", { waitUntil: "networkidle" }); await p.waitForSelector("text=Out for delivery", { timeout: 4000 }).then(() => ok("track: prefilled from ?id=&phone=", true), () => ok("track: prefilled from ?id=&phone=", false));
}
{ // returns
  await p.goto(BASE + "/returns", { waitUntil: "networkidle" });
  const inp = p.locator('input[placeholder="FT-24A7K9"]'); const btn = p.locator('button:has-text("Check my eligibility")').last();
  await inp.fill("FT-24A7K9"); await btn.click(); await p.waitForSelector("text=Yes, 5 days left"); ok("returns: eligible", true);
  await inp.fill("FT-OLD111"); await btn.click(); await p.waitForSelector("text=window ended"); ok("returns: expired", true);
  await p.click('button:has-text("Start a return")'); await p.waitForSelector("text=Select the item", { state: "attached" }).catch(() => {}); ok("returns: 3-step dialog opens", await p.locator('[role="dialog"]').count() > 0);
  await p.screenshot({ path: `${OUT}/returns-dialog.png` });
}
{ // contact
  await p.goto(BASE + "/contact", { waitUntil: "networkidle" });
  await p.click('button:has-text("Send message")'); ok("contact: validates", await p.locator("text=Enter your full name").count() > 0);
  await p.fill('input[placeholder="Your name"]', "Rafiq Hasan"); await p.fill('input[placeholder="01XXXXXXXXX"]', "01712345678"); await p.fill("textarea", "My parcel has not arrived yet, please check.");
  await p.click('button:has-text("Send message")'); await p.waitForSelector("text=Message sent"); ok("contact: ticket number shown", /#FT-T-\d+/.test(await p.locator("main").innerText()));
  ok("contact: channel cards and office", (await p.locator("a[href^='tel:']").count()) > 0 && (await p.locator("a[href^='https://wa.me/']").count()) > 0);
}
{ // plans + calculator
  await p.goto(BASE + "/seller/plans", { waitUntil: "networkidle" });
  const price = () => p.locator("section[aria-label='Growth plan']").innerText();
  const m = await price(); await p.click('button:has-text("Yearly")'); await wait(700); const y = await price();
  ok("plans: toggle changes prices", m.includes("1,199") && y.includes("959"), `${/৳[\d,]+/.exec(m)} → ${/৳[\d,]+/.exec(y)}`);
  await p.goto(BASE + "/sell", { waitUntil: "networkidle" });
  const net = () => p.locator("[data-net]").innerText(); const n0 = await net();
  await p.locator('input[type="range"]').first().fill("3000"); await wait(600); const n1 = await net();
  ok("calculator: updates live, lakh grouping", n0 !== n1 && /৳\d{1,2},\d{2},\d{3}/.test(n0), `${n0} → ${n1}`);
  await p.click('[role="radio"]:has-text("Starter")'); await wait(600); ok("calculator: plan chips change result", (await net()) !== n1);
}
{ // legal toc
  await p.goto(BASE + "/terms", { waitUntil: "networkidle" });
  await p.click('nav.i-toc a:has-text("Payment")'); await wait(900);
  ok("legal: TOC click jumps and highlights", await p.evaluate(() => document.querySelector('nav.i-toc a[aria-current="true"]')?.textContent?.includes("Payment") && Math.abs(document.getElementById("payment").getBoundingClientRect().top) < 140));
  const prog = await p.evaluate(() => getComputedStyle(document.querySelector(".i-progress")).getPropertyValue("--p")); ok("legal: reading progress fills", Number(prog) > 0.05, prog);
  await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight)); await wait(500);
  ok("legal: active item follows scroll to the end", await p.evaluate(() => !document.querySelector('nav.i-toc a[aria-current="true"]')?.textContent?.includes("Who we are")));
  await p.goto(BASE + "/privacy#cookies", { waitUntil: "networkidle" }); ok("cookies anchor exists", await p.locator("#cookies").count() === 1);
}
{ // help search, login
  await p.goto(BASE + "/help", { waitUntil: "networkidle" });
  await p.fill('input[aria-label="Search the help centre"]', "return"); await wait(300); ok("help: live results", (await p.locator('[role="option"]').count()) > 0);
  await p.keyboard.press("ArrowDown"); await p.keyboard.press("Enter"); await p.waitForURL(/\/help\/.+\/.+/, { timeout: 4000 }).then(() => ok("help: keyboard result opens article", true), () => ok("help: keyboard result opens article", false));
  await p.goto(BASE + "/seller/login", { waitUntil: "networkidle" });
  await p.fill('input[placeholder="01XXXXXXXXX or you@shop.com"]', "01712345678"); await p.fill('input[placeholder="Your password"]', "secret12"); await p.click('button[type="submit"]:has-text("Sign in")');
  await p.waitForSelector("text=Signed in (demo)", { timeout: 4000 }).then(() => ok("login: demo sign-in toast", true), () => ok("login: demo sign-in toast", false));
}
await b.close();
console.log(`\n${res.filter(Boolean).length}/${res.length} passed`);
process.exit(res.every(Boolean) ? 0 : 1);
