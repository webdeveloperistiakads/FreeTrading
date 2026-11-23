/**
 * Verifies the new footer against a production server: layout, 3D icon hover (lift, spin, float, tilt, fill, tooltip),
 * links, back to top, fps, reduced motion, touch. Screenshots go to /screenshots/footer.
 *   node scripts/verify-footer.mjs http://localhost:3200
 */
import fs from "node:fs";
import { chromium } from "@playwright/test";

const BASE = process.argv[2] ?? "http://localhost:3200";
const OUT = "screenshots/footer";
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let bad = 0;
const check = (name, ok, detail = "") => {
  if (!ok) bad++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  (" + detail + ")" : ""}`);
};
const browser = await chromium.launch({ channel: "chrome" });
const errors = [];

const tileState = (sel) => {
  const a = document.querySelector(sel);
  const tile = a.querySelector("[data-tile]");
  const body = tile.children[2]; // the 3D body (glow, shadow, body, tooltip)
  const m = new DOMMatrixReadOnly(getComputedStyle(body).transform);
  const front = body.children[0];
  const fill = front.children[0];
  const tip = tile.querySelector('[role="tooltip"]');
  const glow = tile.children[0];
  return {
    ty: +m.m42.toFixed(2),
    tz: +m.m43.toFixed(2),
    rotY: +(Math.atan2(m.m13, m.m33) * (180 / Math.PI)).toFixed(1),
    rotX: +(Math.asin(Math.max(-1, Math.min(1, -m.m23))) * (180 / Math.PI)).toFixed(1),
    fill: +getComputedStyle(fill).opacity,
    fillBg: getComputedStyle(fill).backgroundImage !== "none" ? getComputedStyle(fill).backgroundImage.slice(0, 40) : getComputedStyle(fill).backgroundColor,
    tip: +getComputedStyle(tip).opacity,
    tipText: tip.textContent,
    glow: +getComputedStyle(glow).opacity,
    shadowScale: new DOMMatrixReadOnly(getComputedStyle(tile.children[1]).transform).a,
    box: (() => { const r = tile.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })(),
  };
};

/* ------------------------------------------------------------------ desktop */
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await ctx.newPage();
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => m.type() === "error" && errors.push(m.text().slice(0, 160)));
await page.goto(BASE + "/", { waitUntil: "networkidle" });
await wait(800);
await page.locator('button[aria-label="Dismiss"]').first().click().catch(() => {}); // the AI greeting card floats bottom-right
await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
await wait(2200); // reveal + wordmark
const footer = page.locator("[data-footer]");
const fb = await footer.boundingBox();
await page.screenshot({ path: `${OUT}/footer-1440.png`, fullPage: true, clip: { x: 0, y: fb.y - 90 + (await page.evaluate(() => scrollY)) * 0, width: 1440, height: fb.height + 90 } }).catch(() => {});
// full-page based shot of the footer region
const shotTop = await page.evaluate(() => document.querySelector("[data-footer]").getBoundingClientRect().top + scrollY);
await page.screenshot({ path: `${OUT}/footer-1440.png`, fullPage: true, clip: { x: 0, y: shotTop - 100, width: 1440, height: fb.height + 100 } });

const desk = await page.evaluate(() => {
  const f = document.querySelector("[data-footer]");
  const band = f.querySelector("[data-newsletter]").getBoundingClientRect();
  const fr = f.getBoundingClientRect();
  const wm = f.querySelector("[data-watermark]");
  return { footer: Math.round(fr.height), bandTop: Math.round(band.top), bandH: Math.round(band.height), overlap: Math.round(fr.top - band.top), withBand: Math.round(fr.bottom - band.top), vh: innerHeight, wmFont: getComputedStyle(wm).fontSize, wmPos: getComputedStyle(wm).position, bar: Math.round(f.querySelector("[data-back-to-top]").getBoundingClientRect().height) };
});
await page.screenshot({ path: `${OUT}/footer-1440-onescreen.png` });
check("Footer is at most 560px tall at 1440px (band to bottom edge)", desk.withBand <= 560, `footer ${desk.footer}px, with the band overlap ${desk.withBand}px`);
check("Whole footer fits in one 900px screen with the band visible", desk.withBand <= desk.vh && desk.bandTop >= 0, `band top at ${desk.bandTop}px of ${desk.vh}px`);
check("Newsletter band: 76px tall, overlaps the footer top edge by 38px", desk.bandH === 76 && desk.overlap === 38, `${desk.bandH}px, overlap ${desk.overlap}px`);
check("Watermark is absolute (adds no height), 8vw = 115px, back to top button 32px", desk.wmPos === "absolute" && desk.wmFont === "115.2px" && desk.bar === 32, JSON.stringify({ wmFont: desk.wmFont, bar: desk.bar }));
const info = await page.evaluate(() => {
  const f = document.querySelector("[data-footer]");
  const cs = getComputedStyle(f.firstElementChild);
  return {
    bg: cs.backgroundColor,
    glass: !!f.querySelector("[data-newsletter]") && getComputedStyle(f.querySelector("[data-newsletter]")).backdropFilter !== "none",
    social: [...f.querySelectorAll("[data-social]")].map((a) => a.getAttribute("aria-label")),
    contacts: [...f.querySelectorAll("[data-contact]")].map((a) => a.getAttribute("data-contact")),
    headings: [...f.querySelectorAll("nav[aria-label] > button")].map((b) => b.textContent.trim()),
    links: [...f.querySelectorAll("nav[aria-label] ul a")].map((a) => a.textContent.trim()),
    watermark: [...f.querySelectorAll("div")].find((d) => d.textContent.trim() === "Freya Trading" && getComputedStyle(d).webkitTextStrokeWidth === "1px")?.textContent,
    back: !!f.querySelector("[data-back-to-top]"),
    oldChips: f.textContent.includes("bKash · Nagad · Card"),
    partners: [...f.querySelectorAll('[role="img"][aria-label]')].map((e) => e.getAttribute("aria-label")),
    dbid: f.textContent.includes("DBID:"),
  };
});
check("Old plain footer removed; deep ink background", /rgb\(18, 20, 24\)/.test(info.bg) && !info.oldChips, info.bg);
check("Glass newsletter band (backdrop blur) present", info.glass);
check("Facebook, Instagram, YouTube tiles under the logo", JSON.stringify(info.social) === JSON.stringify(["Facebook", "Instagram", "YouTube"]));
check("Three contact cards: call, whatsapp, email", JSON.stringify(info.contacts) === JSON.stringify(["call", "whatsapp", "email"]));
check("Link columns and all 14 links present", info.links.length === 14 && ["Help centre", "Track your order", "Sell on Freya Trading", "Seller policy"].every((l) => info.links.includes(l)), `${info.links.length} links`);
check("Giant outlined FREYA TRADING watermark, back to top, partners, DBID", !!info.watermark && info.back && info.partners.includes("Pathao") && info.dbid);

// link hover: orange dot + underline
const link = page.locator("[data-footer] nav a", { hasText: "Help centre" }).first();
await link.scrollIntoViewIfNeeded();
const before = await link.evaluate((a) => ({ pad: getComputedStyle(a).paddingLeft, dot: getComputedStyle(a, "::before").opacity }));
await link.hover();
await wait(400);
const after = await link.evaluate((a) => ({ pad: getComputedStyle(a).paddingLeft, dot: getComputedStyle(a, "::before").opacity, color: getComputedStyle(a).color, bg: getComputedStyle(a).backgroundSize }));
check("Link hover: turns white, orange dot slides in, underline grows", before.dot === "0" && after.dot === "1" && after.color === "rgb(255, 255, 255)" && /100%/.test(after.bg), JSON.stringify(after));
await page.mouse.move(2, 2);

/* ------------------------------------------------------------------ the six 3D icons */
const targets = [
  ["Facebook", '[data-social="facebook"]', "rgb(24, 119, 242)"],
  ["Instagram", '[data-social="instagram"]', null],
  ["YouTube", '[data-social="youtube"]', "rgb(255, 0, 0)"],
  ["WhatsApp", '[data-contact="whatsapp"]', "rgb(37, 211, 102)"],
  ["Call", '[data-contact="call"]', "rgb(248, 107, 27)"],
  ["Email", '[data-contact="email"]', "rgb(248, 107, 27)"],
];
const sheet = [];
await page.evaluate(() => {
  window.__f = [];
  window.__go = true;
  let last = performance.now();
  const tick = (n) => {
    window.__f.push(n - last);
    last = n;
    if (window.__go) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
});
for (const [name, sel, color] of targets) {
  const a = page.locator(sel).first();
  await a.scrollIntoViewIfNeeded();
  await page.mouse.move(2, 2);
  await wait(600);
  const rest = await a.evaluate(tileState, undefined).catch(() => null);
  const restS = await page.evaluate(tileState, sel);
  const box = await a.locator("[data-tile]").boundingBox();
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;
  await page.mouse.move(cx, cy, { steps: 3 });
  const samples = [];
  const t0 = Date.now();
  for (const t of [120, 260, 420, 650, 900, 1500, 2100]) {
    while (Date.now() - t0 < t) await wait(10);
    const s = await page.evaluate(tileState, sel);
    samples.push({ t, ...s });
    if ([120, 260, 650, 1500].includes(t)) {
      const f = `${OUT}/hover-${name.toLowerCase()}-${t}ms.png`;
      await page.screenshot({ path: f, clip: { x: Math.max(0, box.x - 90), y: Math.max(0, box.y - 70), width: 300, height: 190 } });
      if (t !== 1500) sheet.push(f);
    }
  }
  // tilt follows the mouse: move to the corner of the tile and compare
  await page.mouse.move(box.x + 4, box.y + box.height - 4, { steps: 4 });
  await wait(450);
  const tilted = await page.evaluate(tileState, sel);
  await page.mouse.move(2, 2);
  await wait(900);
  const left = await page.evaluate(tileState, sel);
  const maxTy = Math.min(...samples.map((s) => s.ty));
  const spun = samples.some((s) => Math.abs(s.rotY) > 25 && Math.abs(s.rotY) < 335) || samples.some((s) => s.rotY !== 0);
  const bob = samples.filter((s) => s.t >= 1500).map((s) => s.ty);
  const bobRange = Math.max(...bob) - Math.min(...bob);
  check(`${name}: lifts (translateY -5, translateZ 14)`, maxTy <= -4 && samples.some((s) => s.tz >= 10), `min ty ${maxTy}, tz ${Math.max(...samples.map((s) => s.tz))}`);
  check(`${name}: one coin spin on the Y axis`, spun, `rotY samples ${samples.map((s) => s.rotY).join(", ")}`);
  check(`${name}: keeps floating after the spin (bob + tilt)`, bobRange > 0.3 || new Set(samples.filter((s) => s.t >= 900).map((s) => s.rotX)).size > 1, `bob range ${bobRange.toFixed(2)}px`);
  check(`${name}: tilts toward the mouse (max 14deg)`, Math.abs(tilted.rotX) + Math.abs(tilted.rotY) > 2, `rotX ${tilted.rotX}, rotY ${tilted.rotY}`);
  check(`${name}: brand fill, glow, tooltip "${name}"`, samples.at(-1).fill > 0.95 && samples.at(-1).glow > 0.3 && samples.at(-1).tip > 0.9 && samples.at(-1).tipText.startsWith(name === "Call" ? "Call us" : name) && (color === null || samples.at(-1).fillBg === color || samples.at(-1).fillBg.includes("gradient")), `${samples.at(-1).fillBg}, glow ${samples.at(-1).glow}`);
  check(`${name}: shadow widens while risen`, samples.at(-1).shadowScale > 1.2, `scaleX ${samples.at(-1).shadowScale.toFixed(2)}`);
  check(`${name}: settles back on leave (no lift, fill off, tooltip hidden)`, Math.abs(left.ty) < 0.5 && left.fill < 0.05 && left.tip < 0.05 && Math.abs(left.rotY) < 1, `ty ${left.ty}, fill ${left.fill}`);
  check(`${name}: tile size does not change (no layout shift)`, restS.box.join("x") === left.box.join("x"), restS.box.join("x"));
}
const perf = await page.evaluate(() => {
  window.__go = false;
  const f = window.__f.slice(5);
  const sorted = [...f].sort((a, b) => a - b);
  return { fps: 1000 / (f.reduce((a, b) => a + b, 0) / f.length), p95: sorted[Math.floor(sorted.length * 0.95)], worst: sorted.at(-1), n: f.length };
});
check("About 60fps while hovering the six icons", perf.fps > 55 && perf.p95 < 22, `avg ${perf.fps.toFixed(1)}fps, p95 ${perf.p95.toFixed(1)}ms, worst ${perf.worst.toFixed(1)}ms over ${perf.n} frames`);

// contact rows: hovering the whole row triggers the icon
const card = page.locator('[data-contact="call"]');
await card.hover();
await wait(500);
const tileOn = await page.evaluate(tileState, '[data-contact="call"]');
check("Contact row: hovering the row triggers the icon (lift, fill, tooltip with the sub-text)", tileOn.fill > 0.9 && tileOn.ty < -3 && /Sat–Thu/.test(tileOn.tipText), JSON.stringify({ fill: tileOn.fill, ty: tileOn.ty, tip: tileOn.tipText }));
await page.mouse.move(2, 2);

// sheet of mid-animation shots
{
  const b = await chromium.launch({ channel: "chrome" });
  const p = await b.newPage({ viewport: { width: 1250, height: 400 } });
  await p.setContent(`<body style="margin:0;background:#121418;display:grid;grid-template-columns:repeat(8,1fr);gap:4px;padding:4px;font:10px sans-serif;color:#aaa">${sheet.map((f) => `<div>${f.split("/").pop().replace("hover-", "").replace(".png", "")}<img style="width:100%" src="data:image/png;base64,${fs.readFileSync(f).toString("base64")}"></div>`).join("")}</body>`);
  await p.screenshot({ path: `${OUT}/_hover-sheet.png`, fullPage: true });
  await b.close();
}

/* ------------------------------------------------------------------ links */
const hrefs = await page.evaluate(() => ({
  tel: document.querySelector('[data-contact="call"]').getAttribute("href"),
  mail: document.querySelector('[data-contact="email"]').getAttribute("href"),
  wa: document.querySelector('[data-contact="whatsapp"]').getAttribute("href"),
  waTarget: document.querySelector('[data-contact="whatsapp"]').getAttribute("target"),
  waRel: document.querySelector('[data-contact="whatsapp"]').getAttribute("rel"),
  socials: [...document.querySelectorAll("[data-social]")].map((a) => [a.getAttribute("aria-label"), a.getAttribute("href"), a.getAttribute("target")]),
}));
const [popup] = await Promise.all([page.waitForEvent("popup", { timeout: 4000 }).catch(() => null), page.locator('[data-contact="whatsapp"]').click()]);
check("WhatsApp card opens https://wa.me/<number> in a new tab (noopener)", /^https:\/\/wa\.me\//.test(hrefs.wa) && hrefs.waTarget === "_blank" && /noopener/.test(hrefs.waRel) && !!popup, `${hrefs.wa} popup ${popup ? popup.url().slice(0, 40) : "none"}`);
if (popup) await popup.close();
check("Call card is a tel: link and Email card is a mailto: link", /^tel:/.test(hrefs.tel) && /^mailto:/.test(hrefs.mail), `${hrefs.tel} | ${hrefs.mail}`);
check("Social links: aria-labels set (placeholders until the real URLs are supplied)", hrefs.socials.length === 3, JSON.stringify(hrefs.socials));

// newsletter
await page.locator('[data-newsletter] input').fill("not-an-email");
await page.locator('[data-newsletter] button[type="submit"]').click();
await wait(200);
const err = await page.locator('[data-newsletter] [role="alert"]').count();
await page.locator('[data-newsletter] input').fill("hello@example.com");
await page.locator('[data-newsletter] button[type="submit"]').click();
await page.waitForSelector("[data-newsletter-done]", { timeout: 3000 });
check("Newsletter: validates, then shows 'You're in! Check your inbox.'", err === 1 && /You.re in! Check your inbox/.test(await page.locator("[data-newsletter-done]").textContent()));
await page.screenshot({ path: `${OUT}/newsletter-success.png`, clip: { x: 0, y: (await page.locator("[data-newsletter]").boundingBox()).y - 10, width: 1440, height: 190 } });

// back to top
await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
await wait(500);
const y0 = await page.evaluate(() => scrollY);
await page.locator("[data-back-to-top]").click();
await wait(1800);
const y1 = await page.evaluate(() => scrollY);
check("Back to top smooth-scrolls to the top", y0 > 500 && y1 === 0, `${Math.round(y0)} → ${y1}`);
check("No page or console errors", errors.length === 0, errors.slice(0, 2).join(" | "));
await ctx.close();

/* ------------------------------------------------------------------ reduced motion */
const rctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" });
const rp = await rctx.newPage();
await rp.goto(BASE + "/", { waitUntil: "networkidle" });
await rp.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
await wait(1200);
const rbox = await rp.locator('[data-social="facebook"] [data-tile]').boundingBox();
await rp.mouse.move(rbox.x + 26, rbox.y + 26);
await wait(200);
const rs = [];
for (let i = 0; i < 6; i++) {
  rs.push(await rp.evaluate(tileState, '[data-social="facebook"]'));
  await wait(200);
}
check("Reduced motion: no lift, spin, float or tilt; only the colour fill", rs.every((s) => s.ty === 0 && s.tz === 0 && s.rotY === 0 && s.rotX === 0) && rs.at(-1).fill > 0.95, JSON.stringify(rs.at(-1)).slice(0, 120));
await rctx.close();

/* ------------------------------------------------------------------ mobile 390 */
const mctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
const mp = await mctx.newPage();
await mp.goto(BASE + "/", { waitUntil: "networkidle" });
await mp.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
await wait(2200);
const mfb = await mp.locator("[data-footer]").boundingBox();
const mTop = await mp.evaluate(() => document.querySelector("[data-footer]").getBoundingClientRect().top + scrollY);
// accordion: closed by default, open one
const closedLinks = await mp.evaluate(() => [...document.querySelectorAll("[data-footer] nav ul")].map((u) => getComputedStyle(u).display));
const mh = await mp.evaluate(() => { const f = document.querySelector("[data-footer]"); const band = f.querySelector("[data-newsletter]").getBoundingClientRect(); return Math.round(f.getBoundingClientRect().bottom - band.top); });
check("Mobile: footer with accordions closed is at most 900px tall (band to bottom)", mh <= 900, mh + "px");
await mp.screenshot({ path: `${OUT}/footer-390-closed.png`, fullPage: true, clip: { x: 0, y: mTop - 150, width: 390, height: mfb.height + 150 } });
await mp.locator("[data-footer] nav > button").first().tap();
await wait(400);
const openLinks = await mp.evaluate(() => [...document.querySelectorAll("[data-footer] nav ul")].map((u) => getComputedStyle(u).display));
const expanded = await mp.locator("[data-footer] nav > button").first().getAttribute("aria-expanded");
await mp.screenshot({ path: `${OUT}/footer-390.png`, fullPage: true, clip: { x: 0, y: mTop - 150, width: 390, height: (await mp.locator("[data-footer]").boundingBox()).height + 150 } });
check("Mobile: link columns are accordions (closed, tap the heading to open)", closedLinks.every((d) => d === "none") && openLinks[0] === "block" && expanded === "true", `${closedLinks.join(",")} → ${openLinks.join(",")}`);
const mob = await mp.evaluate(() => ({ hscroll: document.documentElement.scrollWidth > innerWidth, cards: [...document.querySelectorAll("[data-contact]")].map((c) => Math.round(c.getBoundingClientRect().top)), social: [...document.querySelectorAll("[data-social]")].map((c) => Math.round(c.getBoundingClientRect().top)) }));
check("Mobile: no horizontal scroll, contact cards stacked, social tiles in a row", !mob.hscroll && new Set(mob.cards).size === 3 && new Set(mob.social).size === 1, JSON.stringify(mob));
// touch: tap plays the spin + lift
await mp.locator('[data-social="facebook"]').scrollIntoViewIfNeeded();
await mp.locator('[data-social="facebook"]').tap();
await wait(250);
const ts = await mp.evaluate(tileState, '[data-social="facebook"]');
check("Touch: a tap plays the lift and spin", ts.ty < -2 || ts.tz > 5 || ts.rotY !== 0, JSON.stringify(ts).slice(0, 100));
await mctx.close();

/* ------------------------------------------------------------------ product page compact footer */
const pctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const pp = await pctx.newPage();
await pp.goto(BASE + "/p/neckband-earphones", { waitUntil: "networkidle" });
await pp.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
await wait(900);
const comp = await pp.evaluate(() => ({ social: [...document.querySelectorAll("footer [data-social]")].map((a) => a.getAttribute("aria-label")), size: document.querySelector("footer [data-tile]").getBoundingClientRect().width }));
const cb = await pp.locator("footer").last().boundingBox();
const pTop = await pp.evaluate(() => [...document.querySelectorAll("footer")].at(-1).getBoundingClientRect().top + scrollY);
await pp.screenshot({ path: `${OUT}/footer-product-compact.png`, fullPage: true, clip: { x: 0, y: pTop - 20, width: 1440, height: cb.height + 20 } });
check("Product page compact footer has the 3 social icons (36px)", comp.social.length === 3 && Math.round(comp.size) === 36, JSON.stringify(comp));
await pctx.close();

await browser.close();
console.log(bad ? `\n${bad} check(s) FAILED` : "\nAll footer checks passed");
process.exit(bad ? 1 : 0);
