/** Dropdown system checks. node scripts/verify-dropdowns.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3000"; const OUT = "screenshots/dropdowns"; fs.mkdirSync(OUT, { recursive: true });
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log((c ? "PASS" : "FAIL") + "  " + n + (d ? "  (" + d + ")" : "")); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch();
const open = async (p, name) => { await p.getByRole(name.role ?? "button", { name: name.name }).first().click(); await p.waitForSelector(".dd-panel", { timeout: 5000 }); await wait(700); };

for (const theme of ["deep", "matte"]) {
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 }, ...(theme === "deep" ? { recordVideo: { dir: `${OUT}/vid`, size: { width: 1280, height: 720 } } } : {}) });
  await ctx.addInitScript((t) => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-theme", t); }, theme);
  const p = await ctx.newPage(); const errs = []; p.on("pageerror", (e) => errs.push(e.message.slice(0, 120)));
  await p.goto(BASE + "/dev/dropdowns", { waitUntil: "networkidle" }); await wait(1000);

  const shots = [["menu", { name: /account menu/ }], ["select-sort", { name: "Sort by", role: "combobox" }], ["delivery", { name: "Delivery area", role: "combobox" }], ["variants", { name: "Colour", role: "combobox" }], ["scope", { name: "Search in", role: "combobox" }]];
  for (const [id, sel] of shots) {
    await open(p, sel); await p.screenshot({ path: `${OUT}/${theme}-${id}.png` });
    await p.keyboard.press("Escape"); await wait(450);
  }
  await open(p, { name: "District", role: "combobox" }); await p.keyboard.type("dha", { delay: 40 }); await wait(500); await p.screenshot({ path: `${OUT}/${theme}-combobox-typing.png` });
  if (theme === "deep") {
    ok("combobox: matching letters highlighted (mark)", (await p.locator(".dd-panel mark").count()) > 0);
    ok("combobox: has role combobox + listbox", (await p.locator('[role="combobox"]').count()) > 0 && (await p.locator('[role="listbox"]').count()) > 0);
    await p.keyboard.type("zzz"); await wait(300); ok("combobox: empty state text", await p.getByText("No district found").isVisible());
    await p.keyboard.press("Control+A"); await p.keyboard.press("Backspace"); await p.keyboard.type("dha"); await wait(300);
  }
  await p.keyboard.press("Escape"); await wait(450);
  await p.getByRole("button", { name: "All categories" }).hover(); await wait(500);
  await p.getByRole("link", { name: /Fashion/ }).hover(); await wait(700); await p.screenshot({ path: `${OUT}/${theme}-mega-fashion.png` });
  await p.keyboard.press("Escape"); await wait(450);
  await p.mouse.move(5, 5); await wait(400);
  await p.getByRole("button", { name: "More actions" }).scrollIntoViewIfNeeded(); await open(p, { name: "More actions" });
  const side = await p.locator(".dd-panel").first().getAttribute("data-side"); await p.screenshot({ path: `${OUT}/${theme}-order-actions-up.png` });
  if (theme === "deep") ok("order action menu flips upward near the bottom", side === "top", "data-side=" + side);
  await p.keyboard.press("Escape"); await wait(450);

  if (theme === "deep") {
    // ---- keyboard on Sort
    const sort = p.locator('[aria-label="Sort by"]'); await sort.focus(); await p.keyboard.press("Enter"); await p.waitForSelector('[role="listbox"]'); await wait(500);
    ok("sort: Enter opens, aria-expanded=true", (await sort.getAttribute("aria-expanded")) === "true");
    await p.keyboard.press("ArrowDown"); await p.keyboard.press("ArrowDown"); await wait(150);
    ok("sort: arrows move focus", (await p.evaluate(() => document.activeElement?.textContent ?? "")).includes("Newest first"), await p.evaluate(() => document.activeElement?.textContent));
    await p.keyboard.type("Top"); await wait(250);
    ok("sort: type-ahead jumps to the first match", (await p.evaluate(() => document.activeElement?.textContent ?? "")).includes("Top rated"));
    await p.keyboard.press("Home"); await wait(100); ok("sort: Home jumps to first", (await p.evaluate(() => document.activeElement?.textContent ?? "")).includes("Recommended"));
    await p.keyboard.press("End"); await wait(100); ok("sort: End jumps to last", (await p.evaluate(() => document.activeElement?.textContent ?? "")).includes("Top rated"));
    await p.keyboard.press("Enter"); await wait(900);
    ok("sort: Enter selects and closes", (await sort.textContent())?.includes("Top rated") && (await p.locator(".dd-panel").count()) === 0, (await sort.textContent()));
    await sort.press("Enter"); await wait(500); await p.keyboard.press("Escape"); await wait(500);
    ok("sort: Escape closes and returns focus to the trigger", (await p.evaluate(() => document.activeElement?.getAttribute("aria-label"))) === "Sort by");
    await sort.press("Enter"); await wait(500); await p.keyboard.press("Tab"); await wait(500); ok("sort: Tab closes", (await p.locator(".dd-panel").count()) === 0);
    // ---- keyboard on district
    const dist = p.locator('[aria-label="District"]'); await dist.focus(); await p.keyboard.press("Enter"); await p.waitForSelector(".dd-panel"); await wait(500);
    await p.keyboard.type("sy"); await wait(300); await p.keyboard.press("Enter"); await wait(900);
    ok("district: type + Enter selects, panel closes", (await dist.textContent())?.includes("Sylhet") && (await p.locator(".dd-panel").count()) === 0, (await dist.textContent()));
    // ---- one open at a time
    await p.getByRole("combobox", { name: "Sort by" }).click(); await wait(500);
    await p.getByRole("combobox", { name: "Colour" }).click({ force: true }).catch(() => {}); await wait(120);
    ok("only one dropdown open at a time", (await p.locator(".dd-panel[data-state=open]").count()) <= 1, "open panels: " + (await p.locator(".dd-panel[data-state=open]").count()));
    await p.keyboard.press("Escape"); await wait(500);
    // ---- the shared highlight is a single element
    await p.getByRole("combobox", { name: "Sort by" }).click(); await wait(600); await p.getByRole("option", { name: "Newest first" }).hover(); await wait(400);
    ok("one shared highlight element per list", (await p.locator(".dd-panel .dd-hl").count()) === 1, "highlights: " + (await p.locator(".dd-panel .dd-hl").count()));
    await p.keyboard.press("Escape"); await wait(500);
  }
  ok(theme + ": no page errors", errs.length === 0, errs.join(" | ")); await ctx.close();
}

// ---- recording: normal speed then slow motion
{
  const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir: `${OUT}/vid2`, size: { width: 1280, height: 720 } } });
  await ctx.addInitScript(() => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-theme", "deep"); });
  const p = await ctx.newPage(); await p.goto(BASE + "/dev/dropdowns", { waitUntil: "networkidle" }); await wait(1200);
  const cycle = async (loc, pick) => { await loc.click(); await wait(1100); if (pick) { await pick.hover(); await wait(500); await pick.click(); await wait(800); } else { await p.keyboard.press("Escape"); await wait(600); } };
  await cycle(p.getByRole("combobox", { name: "Sort by" }), p.getByRole("option", { name: "Best selling" }));
  await cycle(p.getByRole("button", { name: /account menu/ }));
  await p.getByRole("combobox", { name: "District" }).click(); await wait(900); await p.keyboard.type("ch", { delay: 150 }); await wait(700); await p.keyboard.press("Enter"); await wait(900);
  await p.getByRole("button", { name: "All categories" }).hover(); await wait(900); await p.getByRole("link", { name: /Mobiles/ }).hover(); await wait(700); await p.getByRole("link", { name: /Fashion/ }).hover(); await wait(900); await p.mouse.move(5, 5); await wait(900);
  await p.getByRole("button", { name: /Slow motion/ }).click(); await wait(300);
  await p.getByRole("combobox", { name: "Delivery area" }).click(); await wait(2600); await p.getByRole("option", { name: /Outside Dhaka/ }).hover(); await wait(1200); await p.getByRole("option", { name: /Outside Dhaka/ }).click(); await wait(2200);
  await ctx.close();
}
await b.close();
for (const d of ["vid", "vid2"]) { const dir = `${OUT}/${d}`; if (fs.existsSync(dir)) { const f = fs.readdirSync(dir).map((n) => [n, fs.statSync(`${dir}/${n}`).size]).sort((a, c) => c[1] - a[1])[0]; if (f) fs.renameSync(`${dir}/${f[0]}`, `${OUT}/${d === "vid" ? "walkthrough-deep" : "recording-normal-then-slow"}.webm`); fs.rmSync(dir, { recursive: true, force: true }); } }
console.log(res.every(Boolean) ? "ALL PASS" : "SOME FAILED");
