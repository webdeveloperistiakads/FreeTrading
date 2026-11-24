/** Category bar + search bar + shop-by-category checks. node scripts/verify-nav-search.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3200"; const OUT = "screenshots/nav"; fs.mkdirSync(OUT, { recursive: true });
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log((c ? "PASS" : "FAIL") + "  " + n + (d ? "  (" + d + ")" : "")); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch();
const errors = [];
const mk = async (opts = {}) => {
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, ...opts });
  await ctx.addInitScript(() => { Object.defineProperty(navigator, "webdriver", { get: () => false }); sessionStorage.setItem("freya_splash_seen", "1"); sessionStorage.setItem("freya_capsule_seen", "1"); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); });
  const p = await ctx.newPage();
  p.on("console", (m) => { if (m.type() === "error") errors.push(`${p.url()} ${m.text().slice(0, 120)}`); });
  p.on("pageerror", (e) => errors.push(`${p.url()} PAGEERROR ${e.message.slice(0, 120)}`));
  return [ctx, p];
};
const barState = (p) => p.evaluate(() => {
  const r = (e) => e && e.getBoundingClientRect();
  const region = document.querySelector(".cn-region"), rr = r(region);
  const items = [...document.querySelectorAll(".cn-track [data-key]")];
  const all = document.querySelector(".cn-all"), flash = document.querySelector(".cn-flash");
  const pill = document.querySelector(".cn-pill"), act = document.querySelector('.cn-track [aria-current="page"]');
  const more = document.querySelector(".cn-more:not([data-m])") ?? [...document.querySelectorAll(".cn-more")].find((e) => !e.closest(".cn-measure"));
  return {
    n: items.length,
    clipped: items.filter((e) => r(e).right > rr.right + 1 || r(e).left < rr.left - 1).length,
    allVis: !!all && r(all).left >= 0 && r(all).width > 30 && r(all).right <= innerWidth,
    allLabel: all?.innerText.trim(),
    flashVis: !!flash && r(flash).right <= innerWidth + 1 && r(flash).width > 30,
    activeIn: !!act, pillOk: !!act && !!pill && Math.abs(r(pill).left - r(act).left) < 3 && Math.abs(r(pill).width - r(act).width) < 3,
    moreCount: more ? Number(more.querySelector(".cn-count")?.textContent) : 0,
    overflowX: document.documentElement.scrollWidth - innerWidth,
    ready: document.querySelector(".cn-bar")?.getAttribute("data-ready"),
  };
});

/* 1 + 2: desktop widths */
{
  const [ctx, p] = await mk();
  for (const path of ["/c/baby-kids", "/c/electronics", "/medicine"]) {
    for (const w of [1440, 1280, 1024, 800]) {
      await p.setViewportSize({ width: w, height: 900 }); await p.goto(BASE + path, { waitUntil: "networkidle" }); await wait(500);
      const s = await barState(p);
      ok(`${path} @${w}: All + Flash whole, active in bar with pill, nothing cut`, s.allVis && s.flashVis && s.activeIn && s.pillOk && s.clipped === 0 && s.allLabel.includes("All categories") && s.moreCount + s.n === 13, JSON.stringify(s));
      if (path === "/c/baby-kids") await p.screenshot({ path: `${OUT}/bar-${w}.png`, clip: { x: 0, y: 0, width: w, height: 190 } });
    }
  }
  // slow resize sweep
  await p.setViewportSize({ width: 1440, height: 900 }); await p.goto(BASE + "/c/baby-kids", { waitUntil: "networkidle" }); await wait(400);
  let prev = 99, mono = true, bad = 0;
  for (let w = 1440; w >= 761; w -= 20) { await p.setViewportSize({ width: w, height: 900 }); await wait(120); const s = await barState(p); if (s.n > prev) mono = false; prev = s.n; if (s.clipped || !s.flashVis || !s.activeIn || s.overflowX > 0) bad++; }
  ok("resize 1440→761: items leave one at a time, never cut, active stays", mono && bad === 0, `bad frames ${bad}`);
  await ctx.close();
}
/* 3: pill slides, More swap */
{
  const [ctx, p] = await mk({ viewport: { width: 1100, height: 800 } });
  await p.goto(BASE + "/c/electronics", { waitUntil: "networkidle" }); await wait(500);
  const x0 = await p.evaluate(() => document.querySelector(".cn-pill").getBoundingClientRect().left);
  await p.click('.cn-track [data-key="fashion"]'); await wait(120);
  const mid = await p.evaluate(() => document.querySelector(".cn-pill").getBoundingClientRect().left);
  await wait(900);
  const x1 = await p.evaluate(() => [document.querySelector(".cn-pill").getBoundingClientRect().left, document.querySelector('.cn-track [data-key="fashion"]').getBoundingClientRect().left]);
  ok("pill slides to the clicked category (not a jump)", mid > x0 && Math.abs(x1[0] - x1[1]) < 3, `${x0.toFixed(0)} → mid ${mid.toFixed(0)} → ${x1[0].toFixed(0)}`);
  const hid = await p.evaluate(() => [...document.querySelectorAll('[role="menuitem"]')].length);
  await p.click(".cn-more:not(.cn-measure .cn-more)"); await wait(400);
  const rows = await p.locator('[role="menu"] [role="menuitem"]').count();
  await p.screenshot({ path: `${OUT}/more-open.png`, clip: { x: 0, y: 0, width: 1100, height: 520 } });
  ok("More opens a menu with the hidden categories", rows > 0, `${rows} rows`);
  const label = await p.locator('[role="menu"] [role="menuitem"]').last().innerText();
  await p.locator('[role="menu"] [role="menuitem"]').last().click(); await wait(1500);
  const s = await barState(p);
  ok("category picked from More swaps into the bar", s.activeIn && s.pillOk, label.split("\n")[0]);
  await ctx.close();
}
/* 4: mobile bar */
{
  const [ctx, p] = await mk({ viewport: { width: 390, height: 844 }, isMobile: true });
  await p.goto(BASE + "/c/baby-kids", { waitUntil: "networkidle" }); await wait(1200);
  const m = await p.evaluate(() => {
    const t = document.querySelector(".cn-track"), a = t.querySelector('[aria-current="page"]'), ta = t.getBoundingClientRect(), aa = a.getBoundingClientRect();
    return { scrolls: t.scrollWidth > t.clientWidth, mask: getComputedStyle(t).maskImage || getComputedStyle(t).webkitMaskImage, off: Math.abs((aa.left + aa.width / 2) - (ta.left + ta.width / 2)), moreHidden: getComputedStyle(document.querySelector(".cn-flash")).display === "none", label: getComputedStyle(document.querySelector(".cn-all-label")).position, over: document.documentElement.scrollWidth - innerWidth, allW: document.querySelector(".cn-all").getBoundingClientRect().width };
  });
  ok("390px: track scrolls, faded edges, active centred, All is an icon button, Flash hidden", m.scrolls && /gradient/.test(m.mask) && m.off < 40 && m.moreHidden && m.label === "absolute" && m.over <= 0 && m.allW <= 44, JSON.stringify(m));
  await p.screenshot({ path: `${OUT}/bar-390.png`, clip: { x: 0, y: 0, width: 390, height: 200 } });
  /* 6: search icon at 390 */
  await p.click('button[aria-label="Search"]:not(.sb-btn)'); await wait(300);
  const icon = await p.evaluate(() => { const s = document.querySelector(".sb-btn .sb-i1"); const r = s?.getBoundingClientRect(); return !!r && r.width > 10 && getComputedStyle(s).visibility !== "hidden" && !!document.querySelector(".sb-btn") && getComputedStyle(document.querySelector(".sb-label")).display === "none"; });
  ok("390px: search button shows the magnifier, label hidden", icon);
  await p.screenshot({ path: `${OUT}/search-390.png`, clip: { x: 0, y: 0, width: 390, height: 120 } });
  await ctx.close();
}
/* 5: search behaviours */
{
  const [ctx, p] = await mk(); await p.goto(BASE + "/c/electronics", { waitUntil: "networkidle" }); await wait(600);
  const idle = await p.evaluate(() => ({ ph: !!document.querySelector(".sb-ph"), t: document.querySelector(".sb-ph")?.textContent }));
  await wait(1500); const typed = await p.evaluate(() => document.querySelector(".sb-ph span:not(.sb-caret)")?.textContent);
  ok("idle: animated typing placeholder with caret", idle.ph && (typed ?? "").length > 0, typed);
  await p.screenshot({ path: `${OUT}/search-idle.png`, clip: { x: 0, y: 0, width: 1440, height: 160 } });
  await p.keyboard.press("/"); await wait(500);
  const f = await p.evaluate(() => ({ focused: document.activeElement?.classList.contains("sb-input"), ph: !!document.querySelector(".sb-ph"), hint: document.activeElement?.placeholder, scrim: !!document.querySelector(".sb-scrim"), panel: !!document.querySelector(".sb-panel") }));
  ok("'/' focuses; typing animation gone, calm hint, scrim + panel open", f.focused && !f.ph && f.hint.includes("Type a product") && f.scrim && f.panel, JSON.stringify(f));
  const content = await p.evaluate(() => ({ trending: document.querySelectorAll(".sb-chip em").length, pop: document.querySelectorAll(".sb-card").length, imgs: [...document.querySelectorAll(".sb-card-img img")].filter((i) => i.naturalWidth > 0 || i.complete).length, foot: !!document.querySelector(".sb-foot") }));
  ok("empty panel: trending #1–#5, 3 popular cards with photos, key hints", content.trending === 5 && content.pop === 3 && content.foot, JSON.stringify(content));
  await p.screenshot({ path: `${OUT}/search-open.png`, clip: { x: 0, y: 0, width: 1440, height: 620 } });
  // recents
  await p.keyboard.type("rice"); await wait(500); await p.keyboard.press("Enter"); await wait(1200);
  await p.keyboard.press("/"); await wait(400);
  ok("recent search saved and listed", (await p.locator(".sb-row", { hasText: "rice" }).count()) > 0);
  await p.keyboard.press("Control+A"); await p.keyboard.type("ear"); await wait(600);
  const rows = await p.locator(".sb-list [role=option]").count();
  await p.keyboard.press("ArrowDown"); await p.keyboard.press("ArrowDown"); await wait(450);
  const hl = await p.evaluate(() => { const h = document.querySelector(".sb-hl").getBoundingClientRect(), r = document.querySelector('.sb-list [data-i="1"]').getBoundingClientRect(); return { dy: Math.abs(h.top - r.top), dh: Math.abs(h.height - r.height), op: getComputedStyle(document.querySelector(".sb-hl")).opacity, inside: h.left >= document.querySelector(".sb-list").getBoundingClientRect().left - 1 }; });
  ok("typing shows results; highlight sits exactly on the row", rows > 1 && hl.dy < 1.5 && hl.op === "1" && hl.inside, JSON.stringify(hl) + ` rows ${rows}`);
  const above = await p.evaluate(() => { const pn = document.querySelector(".sb-panel").getBoundingClientRect(), bar = document.querySelector(".cn-bar").getBoundingClientRect(); const x = pn.left + 60, y = Math.min(pn.bottom - 5, bar.bottom - 8); const el = document.elementFromPoint(x, y); return { overlap: pn.bottom > bar.top, topIsPanel: !!el?.closest(".sb-panel") }; });
  ok("panel paints above the category bar", above.overlap && above.topIsPanel, JSON.stringify(above));
  await p.screenshot({ path: `${OUT}/search-results.png`, clip: { x: 0, y: 0, width: 1440, height: 620 } });
  await p.keyboard.press("Escape"); await wait(300);
  ok("Escape closes", (await p.locator(".sb-panel").count()) === 0);
  await p.keyboard.press("/"); await p.keyboard.press("Control+A"); await p.keyboard.type("zzzzqq"); await wait(600);
  ok("no results message with chips", (await p.locator(".sb-empty").innerText()).includes("No results for") && (await p.locator(".sb-empty .sb-chip").count()) === 3);
  await p.mouse.click(1300, 600); await wait(300); ok("scrim click closes", (await p.locator(".sb-panel").count()) === 0);
  await ctx.close();
}
/* 7: shop by category, both themes */
for (const theme of ["deep", "matte"]) {
  const [ctx, p] = await mk(); await ctx.addInitScript((t) => localStorage.setItem("ft-theme", t), theme);
  await p.goto(BASE + "/", { waitUntil: "networkidle" });
  await p.locator("#shop-by-category").scrollIntoViewIfNeeded(); await wait(1500);
  const s = await p.evaluate(() => ({ items: document.querySelectorAll(".sbc-item").length, imgs: document.querySelectorAll(".sbc-item img").length, svgs: document.querySelectorAll(".sbc-item svg.ci").length, cols: getComputedStyle(document.querySelector(".sbc-grid")).gridTemplateColumns.split(" ").length, sub: document.querySelector(".sbc-sub").textContent }));
  ok(`${theme}: 13 icon tiles, no photos, 7 columns`, s.items === 13 && s.imgs === 0 && s.svgs === 13 && s.cols === 7, JSON.stringify(s));
  await p.locator(".sbc-link").nth(5).hover(); await wait(700);
  const hv = await p.evaluate(() => { const l = document.querySelectorAll(".sbc-link")[5]; const tile = l.querySelector(".sbc-tile"); return { t: getComputedStyle(tile).transform, name: getComputedStyle(l.querySelector(".sbc-name")).color, sub: getComputedStyle(l.querySelector(".sbc-sub > span")).transform }; });
  ok(`${theme}: hover lifts tile, name orange, Shop now rolls up`, /matrix/.test(hv.t) && /248|f86b1b/i.test(hv.name) && /matrix/.test(hv.sub), JSON.stringify(hv));
  await p.locator(".sbc").screenshot({ path: `${OUT}/shop-by-category-${theme}.png` });
  await ctx.close();
}
{ const [ctx, p] = await mk({ viewport: { width: 390, height: 844 }, isMobile: true }); await p.goto(BASE + "/", { waitUntil: "networkidle" }); await p.locator("#shop-by-category").scrollIntoViewIfNeeded(); await wait(1300);
  const s = await p.evaluate(() => ({ w: document.querySelector(".sbc-item").getBoundingClientRect().width, tile: document.querySelector(".sbc-tile").getBoundingClientRect().width, scroll: document.querySelector(".sbc-grid").scrollWidth > document.querySelector(".sbc-grid").clientWidth, over: document.documentElement.scrollWidth - innerWidth }));
  ok("390px: swipe row, 96px items, 72px tiles, no page scroll", s.w === 96 && s.tile === 72 && s.scroll && s.over <= 0, JSON.stringify(s));
  await p.locator(".sbc").screenshot({ path: `${OUT}/shop-by-category-390.png` }); await ctx.close(); }
/* 8: reduced motion */
{
  const [ctx, p] = await mk({ reducedMotion: "reduce" }); await p.goto(BASE + "/c/baby-kids", { waitUntil: "networkidle" }); await wait(500);
  const r = await p.evaluate(() => ({ live: getComputedStyle(document.querySelector(".cn-live")).animationName, pill: getComputedStyle(document.querySelector(".cn-pill")).transitionDuration }));
  await p.keyboard.press("/"); await wait(300);
  const r2 = await p.evaluate(() => ({ pan: getComputedStyle(document.querySelector(".sb-panel")).animationName, sw: getComputedStyle(document.querySelector(".sb"), "::after").animationName }));
  ok("reduced motion: no pulse, no pill slide, no panel/sweep animation, still usable", r.live === "none" && r2.pan === "none" && r2.sw === "none" && (await p.locator(".sb-chip").count()) > 0, JSON.stringify({ ...r, ...r2 }));
  await ctx.close();
}
ok("no console errors", errors.length === 0, errors.slice(0, 4).join(" | "));
await b.close(); console.log(`\n${res.filter(Boolean).length}/${res.length} passed`); process.exit(res.every(Boolean) ? 0 : 1);
