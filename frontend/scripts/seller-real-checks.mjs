/** Layout checks on the real API: overflow, tap targets, per screen, width and theme. */
import { chromium, open, WEB } from "./seller-real-lib.mjs";
const b = await chromium.launch();
const screens = [["dashboard", "/seller"], ["orders", "/seller/orders"], ["products", "/seller/products"], ["product-new", "/seller/products/new"], ["payouts", "/seller/payouts"], ["returns", "/seller/returns"]];
let bad = 0;
for (const width of [360, 768, 1280, 1920]) for (const theme of ["light", "dark"]) {
  const { page, ctx, problems } = await open(b, { width, height: width < 700 ? 780 : 900, theme });
  for (const [name, path] of screens) {
    await page.goto(WEB + path, { waitUntil: "networkidle" }); await page.waitForTimeout(900);
    const r = await page.evaluate(() => {
      const w = document.documentElement.clientWidth;
      const over = document.documentElement.scrollWidth > w + 1;
      const wide = [...document.querySelectorAll("main *, aside *")].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > w + 1 && !e.closest(".sc-table-box"); }).slice(0, 3).map((e) => e.tagName + "." + String(e.className).slice(0, 40));
      const small = [...document.querySelectorAll("a[href], button, input:not([type=hidden]), select, [role=button], [role=combobox]")].filter((e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && (r.height < 39.5 || r.width < 39.5) && !e.closest(".sr-only") && !e.matches("nextjs-portal *, [data-nextjs-dev-tools-button]"); }).slice(0, 4).map((e) => (e.getAttribute("aria-label") || e.innerText || e.tagName).trim().slice(0, 24) + ` ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`);
      return { over, wide, small };
    });
    const flag = r.over || r.wide.length || r.small.length || problems.length;
    if (flag) { bad++; console.log(width, theme, name, JSON.stringify(r), problems.splice(0)); }
  }
  await ctx.close();
}
console.log("done, screens with a finding:", bad);
await b.close();
