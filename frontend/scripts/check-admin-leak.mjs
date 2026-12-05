/**
 * Fails if the staff panel's private address can be read anywhere public: in the built website
 * (browser files, server files, manifests, source maps), in public/ or in public answers of the
 * running site and API, including a stranger's "not found" page after somebody else asked under the
 * private address and the site's minute-long caches ran out (so it takes a few minutes). The
 * address is asked from the backend and never printed.
 *
 *   SITE=http://localhost:3000 API=http://localhost:8010 ADMIN_GATE_KEY=... \
 *     node scripts/check-admin-leak.mjs .next
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const dist = process.argv[2] ?? ".next";
const site = (process.env.SITE ?? "http://localhost:3000").replace(/\/$/, "");
const api = (process.env.API ?? "http://localhost:8010").replace(/\/$/, "");
const key = process.env.ADMIN_GATE_KEY || "freya-local-admin-gate-only";

const config = await fetch(`${api}/internal/gate/config`, { headers: { "x-freya-gate-key": key } });
const names = config.ok ? await config.json() : null;
if (!names?.path || !names.api) throw new Error("The backend did not give the address: check API and ADMIN_GATE_KEY.");
const secrets = [names.path, names.api, ...(key === "freya-local-admin-gate-only" ? [] : [key])];

const found = [];
const look = (where, text) => {
  if (secrets.some((s) => text.includes(s))) found.push(where);
};

let files = 0;
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) {
      if (name !== "cache") walk(path);
      continue;
    }
    files += 1;
    look(path, readFileSync(path, "latin1"));
  }
};
walk(dist);
walk("public");

const maps = readdirSync(join(dist, "static"), { recursive: true }).filter((f) => String(f).endsWith(".map"));

const pages = ["/", "/robots.txt", "/sitemap.xml", "/admin", "/nothing-at-all", "/help", "/login", "/seller"].map((p) => site + p);
pages.push(...["/openapi.json", "/api/v1/site-info", "/api/v1/home", "/api/v1/nothing", "/health"].map((p) => api + p));
for (const url of pages) {
  const res = await fetch(url, { redirect: "manual" });
  look(url, `${JSON.stringify([...res.headers])}\n${await res.text()}`);
}

// a cached page must never carry one visitor's address to the next: ask under the private address
// when the caches have run out, then look at what strangers get
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const stranger = () => `/s${Math.random().toString(36).slice(2, 10)}`;
const inside = [`/${names.path}/orders`, `/${names.path}/a/b/c`, `/${names.api}/admin/me`];
for (const path of inside) {
  await fetch(`${site}${stranger()}/${stranger().slice(1)}`);
  await wait(66_000);
  await fetch(site + path, { redirect: "manual" });
  await wait(4_000);
  for (const other of [`${stranger()}/orders`, `${stranger()}/a/b/c`, stranger(), `${stranger()}/admin/me`]) {
    const res = await fetch(site + other, { redirect: "manual" });
    look(`${other} after somebody asked under the private address`, `${JSON.stringify([...res.headers])}
${await res.text()}`);
  }
}

console.log(`looked at ${files} files and ${pages.length} public answers; source maps for the browser: ${maps.length}`);
if (found.length || maps.length) {
  console.error(`FOUND the private address or the gate key in:\n${found.join("\n")}`);
  process.exit(1);
}
console.log("the private address is nowhere in them");
