/**
 * Starts the production build (`next start`), visits every route, prints the HTTP status of each, then
 * crawls every internal <a href> found on the home page (which includes the header and footer).
 * Exits with code 1 if any route is not 200 or any crawled link is a 404.
 *
 * Run from /frontend after `npm run build`:  node scripts/check-routes.mjs
 */
import { spawn } from "node:child_process";

const PORT = 3200;
const BASE = `http://localhost:${PORT}`;

const routes = [
  ["/", "Home"],
  ["/p/wireless-earbuds-active-noise-cancelling", "Product page (earbuds)"],
  ["/p/smart-watch-1-85-heart-rate", "Product page (smart watch)"],
  ["/p/rice-cooker-1-8l-keep-warm", "Product page (rice cooker)"],
  ["/cart", "Cart"],
  ["/checkout", "Checkout"],
  ["/order/success?o=FT-261109-0042", "Order placed"],
  ["/track", "Track order"],
  ["/categories", "All categories"],
  ["/c/electronics", "Category (electronics)"],
  ["/c/fashion", "Category (fashion)"],
  ["/c/home-kitchen", "Category (home & kitchen)"],
  ["/flash-sale", "Flash sale"],
  ["/search?q=earbuds", "Search"],
  ["/s/sound-corner", "Seller store (Sound Corner)"],
  ["/s/rannaghor-store", "Seller store (Rannaghor Store)"],
  ["/wishlist", "Wishlist"],
  ["/account/orders", "My orders"],
  ["/account/returns", "Account: returns & refunds"],
  ["/account/reviews", "Account: my reviews"],
  ["/account/addresses", "Account: addresses"],
  ["/account/vouchers", "Account: vouchers"],
  ["/account/profile", "Account: profile & security"],
  ["/lp/earbuds", "Ad landing page"],
  ["/help", "Help centre"],
  ["/how-to-buy", "How to buy"],
  ["/how-cod-works", "How cash on delivery works"],
  ["/returns", "Returns & refunds"],
  ["/about", "About us"],
  ["/contact", "Contact us"],
  ["/terms", "Terms & conditions"],
  ["/privacy", "Privacy policy"],
  ["/refund-policy", "Refund policy"],
  ["/shipping-policy", "Shipping policy"],
  ["/seller-policy", "Seller policy"],
  ["/coming-soon", "Coming soon"],
  ["/dev/ui", "UI kit (dev)"],
];

const server = spawn(process.platform === "win32" ? "npx.cmd" : "npx", ["next", "start", "-p", String(PORT)], { stdio: "ignore", shell: true });
const stop = () => { try { spawn("taskkill", ["/pid", String(server.pid), "/T", "/F"], { stdio: "ignore" }); } catch {} server.kill(); };
process.on("exit", stop);

async function waitReady() {
  for (let i = 0; i < 60; i++) {
    try { if ((await fetch(BASE)).status) return; } catch {}
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error("server did not start");
}
const status = async (p) => (await fetch(BASE + p, { redirect: "manual" })).status;

await waitReady();
let bad = 0;
console.log("ROUTE CHECK");
for (const [route, label] of routes) {
  const s = await status(route);
  if (s !== 200) bad++;
  console.log(`${s === 200 ? "PASS" : "FAIL"} ${String(s).padEnd(4)} ${route.padEnd(48)} ${label}`);
}
const notFound = await status("/this-page-does-not-exist");
console.log(`${notFound === 404 ? "PASS" : "FAIL"} ${String(notFound).padEnd(4)} ${"/this-page-does-not-exist".padEnd(48)} custom 404 page (expected 404)`);
if (notFound !== 404) bad++;

console.log("\nLINK CRAWL (every internal <a href> on the home page, header and footer included)");
const html = await (await fetch(BASE + "/")).text();
const hrefs = [...new Set([...html.matchAll(/<a[^>]+href="([^"]+)"/g)].map((m) => m[1]).filter((h) => h.startsWith("/") && !h.startsWith("//")).map((h) => h.split("#")[0]).filter(Boolean))].sort();
let crawlBad = 0;
for (const h of hrefs) {
  const s = await status(h);
  if (s === 404) crawlBad++;
  console.log(`${s === 404 ? "FAIL" : "PASS"} ${String(s).padEnd(4)} ${h}`);
}
console.log(`\n${routes.length + 1} routes checked, ${bad} not as expected. ${hrefs.length} links crawled, ${crawlBad} returned 404.`);
stop();
process.exit(bad || crawlBad ? 1 : 0);
