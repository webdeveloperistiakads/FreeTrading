/** Pharmacy zone + footer checks. node scripts/verify-pharmacy.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3000"; const OUT = "screenshots/pharmacy"; fs.mkdirSync(OUT, { recursive: true });
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log((c ? "PASS" : "FAIL") + "  " + n + (d ? "  (" + d + ")" : "")); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch();
const noWebdriver = () => Object.defineProperty(navigator, "webdriver", { get: () => false });

/* ---------------- capsule loader ---------------- */
{
  const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir: `${OUT}/vid`, size: { width: 1280, height: 720 } } });
  await ctx.addInitScript(noWebdriver); await ctx.addInitScript(() => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); });
  const p = await ctx.newPage(); const t0 = Date.now();
  await p.goto(BASE + "/medicine", { waitUntil: "domcontentloaded" });
  const first = await p.evaluate(() => [document.documentElement.getAttribute("data-capsule"), getComputedStyle(document.getElementById("cap-splash")).display]);
  ok("capsule: visible on the first frame (data-capsule=on, overlay grid)", first[0] === "on" && first[1] === "grid", JSON.stringify(first));
  const dash = await p.evaluate(() => getComputedStyle(document.querySelector("#cap-splash .fs-cap .s")).animationName);
  ok("capsule: outline draws with pure CSS from the start", dash === "c-draw", dash);
  await p.screenshot({ path: `${OUT}/capsule-0.3s.png` }); await wait(600); await p.screenshot({ path: `${OUT}/capsule-0.9s.png` });
  await p.waitForSelector("#cap-splash", { state: "detached", timeout: 8000 });
  const took = Date.now() - t0; ok("capsule: gone after about 1.5 to 2.6s", took < 4000, took + "ms (incl. dev load)");
  ok("capsule: scroll restored + flag saved", (await p.evaluate(() => !document.documentElement.hasAttribute("data-capsule") && sessionStorage.getItem("freya_capsule_seen") === "1")));
  await p.reload({ waitUntil: "domcontentloaded" }); await wait(300);
  ok("capsule: reload in the same tab shows nothing", (await p.evaluate(() => getComputedStyle(document.getElementById("cap-splash") ?? document.body).display !== "grid")));
  await ctx.close();
  const f = fs.readdirSync(`${OUT}/vid`).map((n) => [n, fs.statSync(`${OUT}/vid/${n}`).size]).sort((a, c) => c[1] - a[1])[0]; fs.renameSync(`${OUT}/vid/${f[0]}`, `${OUT}/capsule-first-visit.webm`); fs.rmSync(`${OUT}/vid`, { recursive: true, force: true });
}
{ // click skips at once; other pages never show it
  const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } }); await ctx.addInitScript(noWebdriver); await ctx.addInitScript(() => { sessionStorage.setItem("freya_splash_seen", "1"); });
  const p = await ctx.newPage(); await p.goto(BASE + "/medicine", { waitUntil: "load" }); await wait(200); const t = Date.now(); await p.mouse.click(300, 300);
  await p.waitForSelector("#cap-splash", { state: "detached", timeout: 3000 }); ok("capsule: a click skips it at once", Date.now() - t < 1200, (Date.now() - t) + "ms");
  const q = await ctx.newPage(); await q.goto(BASE + "/about", { waitUntil: "domcontentloaded" }); await wait(300);
  ok("capsule: not on other pages", (await q.evaluate(() => !document.documentElement.hasAttribute("data-capsule") && !document.getElementById("cap-splash"))));
  await ctx.close();
}
{ // reduced motion
  const ctx = await b.newContext({ reducedMotion: "reduce", viewport: { width: 1280, height: 720 } }); await ctx.addInitScript(noWebdriver); await ctx.addInitScript(() => { sessionStorage.setItem("freya_splash_seen", "1"); });
  const p = await ctx.newPage(); await p.goto(BASE + "/medicine", { waitUntil: "domcontentloaded" }); await wait(150);
  const r = await p.evaluate(() => { const els = [...document.querySelectorAll("#cap-splash *")]; return els.filter((e) => { const s = getComputedStyle(e); return s.animationName !== "none" && parseFloat(s.animationDuration) > 0.01; }).length; });
  ok("capsule: reduced motion shows the finished capsule with no animation", r === 0, r + " animated"); await p.waitForSelector("#cap-splash", { state: "detached", timeout: 4000 }); await ctx.close();
}

/* ---------------- /medicine behaviour ---------------- */
{
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, permissions: ["clipboard-read", "clipboard-write"] });
  await ctx.addInitScript(() => { sessionStorage.setItem("freya_splash_seen", "1"); sessionStorage.setItem("freya_capsule_seen", "1"); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); });
  const p = await ctx.newPage(); const errs = []; p.on("console", (m) => m.type() === "error" && errs.push(m.text().slice(0, 140))); p.on("pageerror", (e) => errs.push(e.message.slice(0, 140)));
  await p.goto(BASE + "/medicine", { waitUntil: "networkidle" }); await wait(1500);
  const cards = () => p.locator(".mc:not(.mc-skel)");
  ok("medicine: cards render", (await cards().count()) >= 12, String(await cards().count()));
  // Rx filter
  await p.getByText("Prescription (Rx)", { exact: true }).click(); await wait(900);
  const n = await cards().count(); const rxBadges = await p.locator(".mc:not(.mc-skel) .mc-rx").count();
  ok("Rx filter: every card is an Rx item", n > 0 && n === rxBadges, `${rxBadges}/${n}`);
  await p.goto(BASE + "/medicine", { waitUntil: "networkidle" }); await wait(1500);
  // condition chips
  await p.getByRole("button", { name: "Diabetes care" }).first().click(); await wait(900);
  const names = await p.locator(".mc:not(.mc-skel) .mc-generic").allTextContents();
  ok("condition chip: Diabetes care shows diabetes medicines", names.length > 0 && names.some((t) => /Metformin|Glimepiride|insulin/i.test(t)), names.slice(0, 3).join(" | "));
  await p.goto(BASE + "/medicine?q=feverin", { waitUntil: "networkidle" }); await wait(1500);
  const price1 = await p.locator(".mc:not(.mc-skel) .mc-price").first().textContent();
  await p.locator(".mc:not(.mc-skel) .mc-seg button", { hasText: "Box" }).first().click(); await wait(200);
  const price2 = await p.locator(".mc:not(.mc-skel) .mc-price").first().textContent();
  ok("Strip/Box switch changes the price (x10 per box)", /12/.test(price1 ?? "") && /120/.test(price2 ?? ""), `${price1?.trim()} -> ${price2?.trim()}`);
  // search dropdown + capsule spinner
  await p.goto(BASE + "/medicine", { waitUntil: "networkidle" }); await wait(1200);
  await p.getByLabel("Search medicine").fill("omep"); await wait(120);
  ok("search: capsule spinner while searching", (await p.getByText(/Searching medicine for/).count()) > 0);
  await wait(700); ok("search: suggestions by generic name", (await p.locator(".mp-results a").count()) > 0 && /Gastrocap|Omeprazole/i.test((await p.locator(".mp-results").textContent()) ?? ""));
  // prescription upload validation
  await p.getByLabel("Prescription file").setInputFiles({ name: "note.txt", mimeType: "text/plain", buffer: Buffer.from("x") }); await wait(200);
  ok("prescription: wrong file type is rejected", (await p.getByText("Please choose a JPG, PNG or PDF").count()) > 0);
  await p.getByLabel("Prescription file").setInputFiles({ name: "rx.png", mimeType: "image/png", buffer: Buffer.from("89504e470d0a1a0a", "hex") }); await wait(200);
  ok("prescription: valid file shows name + Send button", (await p.getByText("rx.png").count()) > 0 && (await p.getByRole("button", { name: "Send to pharmacist" }).count()) === 1);
  await p.getByRole("button", { name: "Send to pharmacist" }).click(); await wait(300); ok("prescription: shows capsule spinner 'Uploading prescription…'", (await p.getByText("Uploading prescription…").count()) > 0);
  await wait(1200); ok("prescription: confirmation toast", (await p.getByText("Prescription sent").count()) > 0);
  // add button: capsule spinner
  await p.goto(BASE + "/medicine?q=feverin", { waitUntil: "networkidle" }); await wait(1500);
  await p.getByRole("button", { name: /Add to cart: Feverin/ }).first().click(); await wait(150);
  ok("add to cart: capsule spinner + 'Adding…'", (await p.getByText("Adding…").count()) > 0); await wait(900);
  // Rx item -> checkout requires a prescription
  await p.goto(BASE + "/medicine?q=gastrocap", { waitUntil: "networkidle" }); await wait(1500);
  await p.getByRole("button", { name: /prescription needed: Gastrocap/ }).first().click(); await wait(1100);
  await p.goto(BASE + "/checkout", { waitUntil: "networkidle" }); await wait(1800);
  ok("checkout: 'Prescription needed' block appears for an Rx item", (await p.getByRole("heading", { name: "Prescription needed" }).count()) === 1);
  await p.getByPlaceholder("e.g. Rafiq Hasan").fill("Rafiq Hasan"); await p.locator('input[autocomplete="tel-national"]').fill("01712345678"); await p.locator("textarea").fill("House 12, Road 7, Sector 4, Uttara. Near Rajuk College gate");
  await p.getByRole("button", { name: /Place order/ }).first().click(); await wait(900);
  ok("checkout: Place order is blocked without a prescription", /checkout/.test(p.url()) && (await p.getByText("Please upload your prescription").count()) > 0);
  await p.getByLabel("Prescription file").setInputFiles({ name: "rx.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4 test") }); await wait(1400);
  ok("checkout: prescription uploaded shows in the summary", (await p.getByText("Uploaded", { exact: true }).count()) > 0);
  await p.getByRole("button", { name: /Place order/ }).first().click(); await p.waitForURL(/order\/success\/FT-/, { waitUntil: "commit", timeout: 20000 }); await wait(2500);
  ok("order placed after the prescription upload; invoice notes it", (await p.locator(".inv-sheet").textContent())?.includes("Prescription: uploaded"));
  ok("pharmacy: no console errors", errs.length === 0, errs.slice(0, 2).join(" | "));
  await ctx.close();
}

/* ---------------- footer hover ---------------- */
for (const theme of ["deep", "matte"]) {
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, permissions: ["clipboard-read", "clipboard-write"] });
  await ctx.addInitScript((t) => { sessionStorage.setItem("freya_splash_seen", "1"); localStorage.setItem("ft-theme", t); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); }, theme);
  const p = await ctx.newPage(); const errs = []; p.on("pageerror", (e) => errs.push(e.message.slice(0, 140)));
  await p.goto(BASE + "/about", { waitUntil: "networkidle" }); await wait(1200);
  await p.locator("footer").scrollIntoViewIfNeeded(); await p.evaluate(() => scrollTo(0, document.body.scrollHeight)); await wait(1500);
  await p.screenshot({ path: `${OUT}/footer-${theme}-rest.png` });
  const link = p.locator("footer .f-link", { has: p.locator(".f-arrow") }).first(); const box0 = await link.locator(".f-label").boundingBox();
  await link.hover(); await wait(700);
  const h = await link.evaluate((el) => { const l = el.querySelector(".f-label"); const a = getComputedStyle(l, "::after"); const arrow = getComputedStyle(el.querySelector(".f-arrow")); const sib = [...el.closest("ul").querySelectorAll(".f-link")].filter((x) => x !== el).map((x) => getComputedStyle(x).opacity); return { underline: a.transform, origin: a.transformOrigin.split(" ")[0], arrowOp: arrow.opacity, sibOp: sib[0], color: getComputedStyle(el).color }; });
  const box1 = await link.locator(".f-label").boundingBox();
  if (theme === "deep") {
    ok("footer link: underline draws in (scaleX 1)", /matrix\(1,/.test(h.underline), h.underline);
    ok("footer link: arrow slides in (opacity 1)", h.arrowOp === "1", h.arrowOp);
    ok("footer link: the other links in the column dim to .5", h.sibOp === "0.5", h.sibOp);
    ok("footer link: text never jumps sideways", Math.abs(box1.x - box0.x) < 0.5, `${box0.x} -> ${box1.x}`);
  }
  await p.screenshot({ path: `${OUT}/footer-${theme}-link-hover.png` });
  for (const k of ["facebook", "instagram", "youtube"]) { await p.locator(`[data-social="${k}"]`).hover(); await wait(650); const col = await p.locator(`[data-social="${k}"]`).evaluate((el) => ({ clip: getComputedStyle(el, "::before").clipPath, tip: getComputedStyle(el.parentElement.querySelector(".f-tip")).opacity })); if (theme === "deep") ok(`social ${k}: colour fills from the bottom + tooltip`, /circle\(75/.test(col.clip) && col.tip === "1", JSON.stringify(col)); if (k === "facebook") await p.screenshot({ path: `${OUT}/footer-${theme}-social.png` }); }
  await p.locator('[data-contact="call"]').hover(); await wait(700);
  const copyOp = await p.locator('[data-contact="call"] .f-copy').evaluate((el) => getComputedStyle(el).opacity);
  await p.screenshot({ path: `${OUT}/footer-${theme}-contact.png` });
  await p.locator('[data-contact="call"]').click(); await wait(250);
  const done = await p.locator('[data-contact="call"] .f-copy').textContent(); const clip = await p.evaluate(() => navigator.clipboard.readText());
  if (theme === "deep") { ok("contact row: Copy chip slides in on hover", copyOp === "1", copyOp); ok("contact row: click copies and shows 'Copied'", /Copied/.test(done ?? "") && clip.length > 5, `${done?.trim()} / ${clip}`); }
  await wait(1900); ok(theme + ": 'Copied' goes back to 'Copy' after 1.6s", /Copy$/.test(((await p.locator('[data-contact="call"] .f-copy').textContent()) ?? "").trim()));
  await p.locator(".f-top").hover(); await wait(200); await p.screenshot({ path: `${OUT}/footer-${theme}-top.png` });
  ok(theme + ": footer has no page errors", errs.length === 0, errs.join(" | ")); await ctx.close();
}
await b.close(); console.log(res.every(Boolean) ? "ALL PASS" : "SOME FAILED");
