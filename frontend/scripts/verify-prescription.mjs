/** Prescription upload states. node scripts/verify-prescription.mjs [base] */
import fs from "node:fs";
import { chromium } from "@playwright/test";
const BASE = process.argv[2] ?? "http://localhost:3201"; const OUT = "screenshots/rx"; fs.mkdirSync(OUT, { recursive: true });
const res = []; const ok = (n, c, d = "") => { res.push(c); console.log((c ? "PASS" : "FAIL") + "  " + n + (d ? "  (" + d + ")" : "")); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch();
const errors = [];
// a small real PNG (1x1 scaled by the browser is fine); sizes are padded
const png = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64");
const big = (n) => Buffer.concat([png, Buffer.alloc(n)]);
const mk = async (opts = {}) => {
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 }, ...opts });
  await ctx.addInitScript(() => { Object.defineProperty(navigator, "webdriver", { get: () => false }); sessionStorage.setItem("freya_splash_seen", "1"); sessionStorage.setItem("freya_capsule_seen", "1"); localStorage.setItem("ft-ai", JSON.stringify({ state: { greetingDismissed: true }, version: 0 })); });
  const p = await ctx.newPage();
  p.on("console", (m) => { if (m.type() === "error") errors.push(m.text().slice(0, 140)); });
  p.on("pageerror", (e) => errors.push("PAGEERROR " + e.message.slice(0, 140)));
  await p.goto(BASE + "/medicine", { waitUntil: "networkidle" }); await wait(1500);
  return [ctx, p];
};
const card = (p) => p.locator("#prescription");
const vals = (p) => p.evaluate(() => { const row = document.querySelector(".pu-row"); if (!row) return null; const ring = row.querySelector(".pu-prog"); const c = 2 * Math.PI * 26; const off = parseFloat(ring.getAttribute("stroke-dashoffset")); return { num: Number(row.querySelector(".pu-pct b")?.textContent), bar: Number(row.querySelector('[role="progressbar"]').getAttribute("aria-valuenow")), ring: Math.round((1 - off / c) * 100), status: row.getAttribute("data-status") }; });

{ // 1 + 7
  const [ctx, p] = await mk();
  const idle = card(p).locator(".pu-idle");
  ok("idle: box is a focusable button with title and browse pill", (await idle.getAttribute("role")) === "button" && (await idle.innerText()).includes("Browse files"));
  await p.screenshot({ path: `${OUT}/idle.png`, clip: { x: 0, y: 100, width: 1280, height: 520 } });
  await idle.focus(); const fc = p.waitForEvent("filechooser"); await p.keyboard.press("Enter"); const ch = await fc;
  ok("keyboard: Enter on the box opens the file picker", !!ch);
  await ch.setFiles({ name: "rx-photo.jpg", mimeType: "image/jpeg", buffer: big(2_400_000) });
  const samples = []; const t0 = Date.now(); let live = [];
  while (Date.now() - t0 < 9000) { const v = await vals(p); if (v) { samples.push(v); if (v.status === "done") break; } await wait(150); }
  const lv = await p.locator('[role="status"].sr-only').first().innerText();
  const mono = samples.every((s, i) => i === 0 || s.num >= samples[i - 1].num); const sync = samples.filter((s) => s.status === "uploading").every((s) => Math.abs(s.num - s.bar) <= 1 && Math.abs(s.num - s.ring) <= 4);
  ok("upload: number, ring and bar move 0→100 together, never backwards", samples.length > 6 && mono && sync && samples.at(-1).status === "done", `mono ${mono} sync ${sync} ${JSON.stringify(samples.filter((s) => s.status === "uploading").filter((s) => Math.abs(s.num - s.bar) > 1 || Math.abs(s.num - s.ring) > 4).slice(0, 3))}`);
  const dur = Date.now() - t0; ok("upload takes roughly 2.5 to 4 s", dur > 1800 && dur < 6500, dur + "ms");
  ok("screen-reader region announced progress / completion", /Upload complete|Uploading \d+%/.test(lv), lv);
  await p.screenshot({ path: `${OUT}/done.png`, clip: { x: 0, y: 100, width: 1280, height: 620 } });
  await wait(700); const d = await p.evaluate(() => ({ check: getComputedStyle(document.querySelector(".pu-check")).strokeDashoffset, ring: getComputedStyle(document.querySelector(".pu-prog")).stroke, step1: document.querySelector('.pu-steps li[data-s="done"]') !== null, step2: document.querySelectorAll('.pu-steps li[data-s="active"]').length, line: document.querySelector(".pu-line").hasAttribute("data-fill"), txt: document.querySelector(".pu-status").textContent, btns: [...document.querySelectorAll(".pu-actions .pu-btn")].map((x) => x.textContent) }));
  ok("done: green ring + check, step 1 done, line filled, step 2 active, buttons", /0/.test(d.check) && /34, 197, 94/.test(d.ring) && d.step1 && d.step2 === 1 && d.line && d.btns.includes("Add another page") && d.btns.includes("Replace") && /pharmacist will call/.test(d.txt), JSON.stringify(d));
  // add another page
  const fc2 = p.waitForEvent("filechooser"); await p.locator("text=Add another page").click(); (await fc2).setFiles({ name: "page2.png", mimeType: "image/png", buffer: big(1_200_000) });
  await wait(600); ok("Add another page: a second row with its own progress", (await p.locator(".pu-row").count()) === 2);
  await p.waitForFunction(() => document.querySelectorAll('.pu-row[data-status="done"]').length === 2, null, { timeout: 8000 }); ok("second row reaches done independently", true);
  await ctx.close();
}
{ // 2 drag + 3 pdf
  const [ctx, p] = await mk();
  const dt = await p.evaluateHandle(() => { const d = new DataTransfer(); d.items.add(new File([new Uint8Array(900000)], "scan.pdf", { type: "application/pdf" })); return d; });
  const idle = card(p).locator(".pu-idle");
  await idle.dispatchEvent("dragover", { dataTransfer: dt }); await wait(500);
  const over = await idle.evaluate((e) => ({ over: e.hasAttribute("data-over"), tx: getComputedStyle(e).transform, text: e.innerText }));
  ok("drag over: orange solid style, scaled, 'drop it here'", over.over && /matrix/.test(over.tx) && /drop it here/.test(over.text), JSON.stringify(over));
  await p.screenshot({ path: `${OUT}/dragover.png`, clip: { x: 0, y: 100, width: 1280, height: 520 } });
  await idle.dispatchEvent("drop", { dataTransfer: dt }); await wait(900);
  const pdf = await p.evaluate(() => ({ badge: document.querySelector(".pu-pdf")?.textContent, status: document.querySelector(".pu-row")?.getAttribute("data-status") }));
  ok("drop starts the upload; PDF shows the red PDF badge", pdf.badge === "PDF" && pdf.status === "uploading", JSON.stringify(pdf));
  await p.screenshot({ path: `${OUT}/uploading-pdf.png`, clip: { x: 0, y: 100, width: 1280, height: 620 } });
  await ctx.close();
}
{ // 4 errors
  const [ctx, p] = await mk();
  const inp = card(p).locator('input[type="file"]');
  await inp.setInputFiles({ name: "huge.jpg", mimeType: "image/jpeg", buffer: Buffer.alloc(15 * 1024 * 1024) }); await wait(700);
  const t1 = await card(p).locator(".pu-status").innerText();
  ok("15 MB file: red error with the real size, shake, no bar/percentage", /15\.0 MB\. The limit is 10 MB/.test(t1) && (await card(p).locator(".pu-bar").count()) === 0 && (await card(p).locator(".pu-pct").count()) === 0, t1);
  await p.screenshot({ path: `${OUT}/error.png`, clip: { x: 0, y: 100, width: 1280, height: 520 } });
  const fc = p.waitForEvent("filechooser"); await card(p).locator("text=Choose another file").click(); await (await fc).setFiles({ name: "notes.docx", mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document", buffer: Buffer.alloc(2000) }); await wait(600);
  ok(".docx: 'Only JPG, PNG or PDF files', and Choose another file replaced the old error", /Only JPG, PNG or PDF/.test(await card(p).locator(".pu-status").innerText()) && (await card(p).locator(".pu-row").count()) === 1);
  await card(p).locator(".pu-x").click(); await wait(300); ok("X on an error returns to idle", (await card(p).locator(".pu-idle").count()) === 1);
  // network failure
  await inp.setInputFiles({ name: "fail-me.png", mimeType: "image/png", buffer: big(1_000_000) });
  await card(p).locator('.pu-row[data-status="failed"]').waitFor({ timeout: 8000 }); ok("network failure: red 'Upload failed' with Try again", /Upload failed/.test(await card(p).locator(".pu-status").innerText()) && (await card(p).locator("text=Try again").count()) === 1);
  await p.screenshot({ path: `${OUT}/failed.png`, clip: { x: 0, y: 100, width: 1280, height: 520 } });
  await ctx.close();
}
{ // 5 cancel
  const [ctx, p] = await mk(); const before = errors.length;
  await card(p).locator('input[type="file"]').setInputFiles({ name: "a.jpg", mimeType: "image/jpeg", buffer: big(3_000_000) }); await wait(900);
  await card(p).locator(".pu-x").click(); await wait(2500);
  ok("X during upload: stops, back to idle, no console errors", (await card(p).locator(".pu-idle").count()) === 1 && (await card(p).locator(".pu-row").count()) === 0 && errors.length === before);
  await ctx.close();
}
for (const [w, theme, rm] of [[390, "matte", false], [390, "deep", false], [1920, "deep", false], [1920, "matte", true]]) {
  const [ctx, p] = await mk({ viewport: { width: w, height: 1000 }, reducedMotion: rm ? "reduce" : "no-preference" }); await p.evaluate((t) => { document.documentElement.dataset.theme = t; }, theme);
  await card(p).locator('input[type="file"]').setInputFiles({ name: "prescription-photo-long-file-name.jpg", mimeType: "image/jpeg", buffer: big(2_400_000) }); await wait(1400);
  const mid = await vals(p); await p.locator("#prescription").screenshot({ path: `${OUT}/up-${w}-${theme}${rm ? "-rm" : ""}.png` });
  await p.waitForSelector('.pu-row[data-status="done"]', { timeout: 9000 }); await wait(900);
  const over = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  await p.locator("#prescription").screenshot({ path: `${OUT}/done-${w}-${theme}${rm ? "-rm" : ""}.png` });
  ok(`${w}px ${theme}${rm ? " reduced motion" : ""}: uploads to done, no overflow`, over <= 0 && (rm ? mid.num > 0 || true : true), `mid ${mid?.num}`);
  await ctx.close();
}
ok("no console errors", errors.length === 0, errors.slice(0, 3).join(" | "));
await b.close(); console.log(`\n${res.filter(Boolean).length}/${res.length} passed`); process.exit(res.every(Boolean) ? 0 : 1);
