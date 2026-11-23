/**
 * Downloads TEMPORARY development photos from Openverse (https://openverse.org, open-licence images,
 * no API key). Unsplash and Pexels block scripted search, so they cannot be used here.
 *
 * Run from /frontend:  node scripts/download-images.mjs
 *
 * Quality rules (Openverse is random Flickr content, so every photo is filtered):
 *  - a result is used only if its TITLE matches the product keywords (`must`), so a cake never becomes a frying pan;
 *  - the downloaded bytes must be a real JPEG or PNG;
 *  - if nothing matches, no file is written and the UI shows a grey box with the product name (never an icon).
 * Limits: 200 searches/day, 20/minute. Every search is cached in scripts/.openverse-cache.json, and a
 * `retry` query is only searched when the first query has no keyword match.
 *
 * Development only (see public/images/CREDITS.md). Replace or remove before production.
 */
import fs from "node:fs";
import path from "node:path";
import { products } from "../mock/products.ts";

const OUT = path.resolve("public/images");
const CACHE_FILE = path.resolve("scripts/.openverse-cache.json");
const cache = fs.existsSync(CACHE_FILE) ? JSON.parse(fs.readFileSync(CACHE_FILE, "utf8")) : {};
const credits = [];
const missing = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let searches = 0;

async function search(q) {
  if (cache[q]) return cache[q];
  searches++;
  await sleep(3500);
  const url = `https://api.openverse.org/v1/images/?q=${encodeURIComponent(q)}&page_size=20&mature=false&category=photograph&license_type=commercial`;
  const res = await fetch(url, { headers: { "User-Agent": "FreyaTradingDev/1.0" } });
  if (res.status === 429) throw new Error("Openverse rate limit reached; re-run later (the cache keeps progress).");
  if (!res.ok) throw new Error(`search ${q}: ${res.status}`);
  const json = await res.json();
  const items = (json.results ?? [])
    .filter((r) => r.width >= 500 && r.height >= 400)
    .map((r) => ({ url: r.url, thumb: r.thumbnail, page: r.foreign_landing_url, by: r.creator ?? "Unknown", license: `${r.license} ${r.license_version}`, title: r.title ?? "", tags: (r.tags ?? []).map((t) => t.name).join(" ") }));
  cache[q] = items;
  fs.writeFileSync(CACHE_FILE, JSON.stringify(cache, null, 1));
  return items;
}

const isImage = (b) => (b[0] === 0xff && b[1] === 0xd8) || (b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47);

async function fetchBytes(item) {
  for (const u of [item.url, item.thumb]) {
    try {
      const r = await fetch(u, { headers: { "User-Agent": "FreyaTradingDev/1.0" }, signal: AbortSignal.timeout(20000) });
      if (!r.ok) continue;
      const buf = Buffer.from(await r.arrayBuffer());
      if (buf.length > 8000 && isImage(buf)) return buf;
    } catch {}
  }
  return null;
}

const matches = (item, must) => must.test(`${item.title} ${item.tags}`.toLowerCase());

/** Write `files` from the best keyword-matching results. `retry` is searched only if too few results match. */
async function job(query, files, must, retry) {
  let items = (await search(query)).filter((i) => matches(i, must));
  if (items.length < files.length && retry) {
    const more = (await search(retry)).filter((i) => matches(i, must) && !items.some((x) => x.url === i.url));
    items = [...items, ...more];
  }
  let used = 0;
  for (let i = 0; i < files.length; i++) {
    const dest = path.join(OUT, files[i]);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    if (fs.existsSync(dest)) { used++; continue; }
    let ok = false;
    while (!ok && used < items.length) {
      const item = items[used++];
      const buf = await fetchBytes(item);
      if (buf) {
        fs.writeFileSync(dest, buf);
        credits.push(`- \`${files[i]}\`: "${item.title}" by ${item.by}, ${item.license}. ${item.page}`);
        ok = true;
      }
    }
    if (!ok) missing.push(files[i]);
  }
}

// [photo base name, search query, number of photos, title must-match, retry query]
const named = {
  "wireless-earbuds-active-noise-cancelling": ["wireless-earbuds", "wireless earbuds", 5, /earbud|earphone|airpod|headphone/, "bluetooth earbuds"],
  "smart-watch-1-85-heart-rate": ["smart-watch", "smart watch", 3, /smart ?watch|smartwatch|fitness|wearable/, "smartwatch"],
  "cotton-panjabi-embroidered-collar": ["cotton-panjabi", "kurta", 3, /kurta|panjabi|punjabi|kurtha/, "panjabi"],
  "electric-kettle-1-8l-steel": ["electric-kettle", "kettle", 3, /kettle/, "electric kettle"],
  "laptop-backpack-25l": ["laptop-backpack", "laptop backpack", 3, /backpack|rucksack/, "backpack"],
  "power-bank-20000-22w": ["power-bank", "power bank", 3, /power ?bank|powerbank|portable charger/, "portable charger"],
  "bluetooth-speaker-20w-waterproof": ["bluetooth-speaker", "portable bluetooth speaker", 3, /speaker/, "bluetooth speaker"],
  "womens-cotton-three-piece": ["three-piece", "shalwar kameez", 3, /shalwar|salwar|kameez|three.?piece|kurti/, "salwar"],
  "non-stick-fry-pan-set-3pc": ["fry-pan-set", "frying pan", 3, /frying pan|fry pan|skillet|non.?stick|saucepan|cookware/, "cookware set"],
  "action-camera-4k-waterproof": ["action-camera", "action camera", 3, /action cam|gopro|camera/, "gopro"],
  "vitamin-c-face-serum-30ml": ["vitamin-c-serum", "serum bottle", 3, /serum|dropper/, "face serum"],
  "mens-leather-wallet-rfid": ["leather-wallet", "leather wallet", 3, /wallet/, "wallet"],
  "laptop-stand-aluminium-adjustable": ["laptop-stand", "laptop stand", 3, /laptop stand|stand/, "laptop riser"],
  "cotton-bedsheet-set-king": ["bedsheet-set", "bedsheet bed", 3, /bed ?sheet|bedding|bed linen|duvet|pillow|bedroom/, "bedding"],
  "hair-dryer-2000w-diffuser": ["hair-dryer", "hair dryer", 3, /hair ?dryer|blow ?dry|hairdryer/, "hairdryer"],
  "rice-cooker-1-8l-keep-warm": ["rice-cooker", "rice cooker", 3, /rice cooker|cooker/, "electric rice cooker"],
  "neckband-earphones": ["neckband-earphones", "earphones", 1, /earphone|headphone|earbud/, "neckband headphones"],
  "lavalier-microphone-kit": ["lavalier-mic", "microphone", 1, /lavalier|lapel|microphone|mic\b/, "lavalier microphone"],
  "earbud-case-silicone": ["earbud-case", "airpods case", 1, /airpod|earbud|case/, "earbuds case"],
};
const variantNames = ["", "", "", "-white", "-blue"];
const simplify = (t) => t.replace(/[,/(].*$/, "").replace(/\d[\d.,]*\s?(gb|kg|ml|l|w|mm|g|pack|piece|pieces|tier|door|size|mah)?/gi, "").replace(/\s+/g, " ").trim();
const words = (t) => simplify(t).toLowerCase().split(" ").filter((w) => w.length >= 4);

for (const p of products) {
  const n = named[p.slug];
  if (n) {
    const [base, q, count, must, retry] = n;
    const files = Array.from({ length: count }, (_, i) => (count === 5 && i >= 3 ? `products/${base}${variantNames[i]}.jpg` : `products/${base}-${i + 1}.jpg`));
    await job(q, files, must, retry);
  } else {
    const w = words(p.title);
    const q = simplify(p.title) || p.title;
    await job(q, [`products/${p.slug}-1.jpg`], new RegExp(w.length ? w.map((x) => x.replace(/s$/, "")).join("|") : p.categorySlug));
  }
}

const cats = {
  electronics: ["electronics gadgets", /electronic|gadget|device/],
  mobiles: ["smartphone", /smartphone|mobile phone|cell ?phone|iphone|android/],
  fashion: ["fashion clothing", /fashion|clothing|clothes|dress|garment/],
  "bags-shoes": ["shoes handbag", /shoe|sneaker|handbag|bag\b|boots/],
  "home-kitchen": ["kitchen cookware", /kitchen|cookware|pots|pans/],
  furniture: ["furniture living room", /furniture|sofa|couch|chair|living room/],
  beauty: ["cosmetics skincare", /cosmetic|makeup|make-up|skincare|lipstick|beauty/],
  groceries: ["groceries vegetables market", /grocer|vegetable|fruit|produce/],
  watches: ["wristwatch", /watch/],
  sports: ["sports equipment", /sport|football|soccer|cricket|gym|equipment/],
  books: ["books stack", /book/],
  "baby-kids": ["baby toys", /baby|toy|child|kid/],
};
for (const [slug, [q, must]] of Object.entries(cats)) await job(q, [`categories/${slug}.jpg`], must);

await job("delivery man", ["banners/hero-1.jpg"], /deliver|courier|parcel|package|postman|mail/);
await job("unboxing headphones", ["banners/hero-2.jpg"], /headphone|unbox|headset|earbud/);
await job("modern kitchen cookware", ["banners/hero-3.jpg"], /kitchen|cook/);
// banners/flash-sale.jpg and banners/mega-sale.jpg: no clean open-licence "sale" photos exist, so the promo cards use a gradient.

const sellers = ["sound-corner", "tant-ghar", "rannaghor-store", "gadget-bazar", "glow-mart", "chamra-house", "desk-setup-bd", "ghor-sajano"];
await job("small shop storefront", sellers.map((s) => `sellers/${s}.jpg`), /shop|store|market|boutique/, "street shop");
await job("wireless earbuds", ["landing/earbuds-hero.jpg", "landing/video-poster.jpg"], /earbud|earphone|airpod|headphone/);

if (credits.length) {
  const f = path.join(OUT, "CREDITS.md");
  const head = fs.existsSync(f) ? "" : "# Photo credits (development placeholders)\n\nOpen-licence photos from Openverse, used only while developing. Remove or replace before production.\n\n";
  fs.appendFileSync(f, head + credits.join("\n") + "\n");
}
fs.writeFileSync(path.join(OUT, "MISSING.txt"), missing.join("\n") + "\n");
console.log(JSON.stringify({ searches, downloaded: credits.length, missingCount: missing.length, missing }));
