/**
 * Checks every image slot in the mock data against the files on disk.
 * Run from /frontend:  npx jiti scripts/check-images.mjs     (npm run check:images)
 * Exit code 1 if any file is missing.
 */
import fs from "node:fs";
import { products } from "../mock/products.ts";

const read = (p) => JSON.parse(fs.readFileSync(p, "utf8"));
const cats = read("mock/categories.json");
const sellers = read("mock/sellers.json");
const exists = (p) => fs.existsSync("public" + p);
const missing = [];
const slots = [];

// Products: every product needs 3 photos named <slug>-1..3.webp (the first is the clean product shot).
const photoBase = (p) => p.images?.[0]?.replace(/-\d+\.\w+$/, "") ?? `/images/products/${p.slug}`;
for (const p of products) {
  for (let i = 1; i <= 3; i++) {
    const want = `/images/products/${p.slug}-${i}.webp`;
    slots.push(want);
    if (!exists(want)) missing.push(`${want}   (${p.title})`);
  }
}
for (const c of cats) {
  const want = `/images/categories/${c.slug}.webp`;
  slots.push(want);
  if (!exists(want)) missing.push(`${want}   (category ${c.name})`);
}
// Also: every path the data actually uses right now must exist (catches stale names).
for (const p of products) for (const img of p.images ?? []) if (!exists(img)) missing.push(`${img}   (referenced by ${p.slug}, file not on disk)`);
for (const s of sellers) if (s.image && !exists(s.image)) missing.push(`${s.image}   (seller ${s.name})`);

console.log(`${slots.length} image slots checked (${products.length} products x 3 + ${cats.length} categories)`);
for (const m of missing) console.log("MISSING " + m);
console.log(`${missing.length} missing`);
process.exit(missing.length ? 1 : 0);
