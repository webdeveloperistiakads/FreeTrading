/**
 * Removes photos that were reviewed by eye and judged wrong, then writes mock/photo-manifest.json
 * (the list of photo files that really exist) so the UI never points at a missing file.
 * Run from /frontend after download-images.mjs:  node scripts/curate-images.mjs
 */
import fs from "node:fs";
import path from "node:path";

const root = path.resolve("public/images");
const reject = `
products/action-camera-2 products/action-camera-3 products/bluetooth-speaker-1 products/cotton-panjabi-1 products/cotton-panjabi-2
products/earbud-case-1 products/electric-kettle-2 products/electric-kettle-3 products/fry-pan-set-1 products/fry-pan-set-3 products/hair-dryer-2
products/laptop-backpack-1 products/laptop-backpack-2 products/neckband-earphones-1 products/power-bank-1 products/power-bank-3
products/rice-cooker-2 products/smart-watch-1 products/smart-watch-3 products/three-piece-2 products/laptop-stand-1
products/couple-watch-set-watches-1 products/girls-frock-fashion-1 products/ladies-handbag-bags-shoes-1 products/notebook-set-5-pack-books-1
products/office-chair-mesh-furniture-1 products/perfume-50-ml-beauty-1 products/running-shoes-bags-shoes-1 products/stroller-foldable-baby-kids-1
products/sunscreen-spf-50-beauty-1 products/tea-leaves-500-g-groceries-1 products/water-bottle-1-l-sports-1 products/football-size-5-sports-1
products/cricket-bat-sports-1 products/skipping-rope-sports-1 products/blender-600-w-home-kitchen-1 products/building-blocks-baby-kids-1
products/children-s-story-book-books-1 products/dates-1-kg-groceries-1 products/dinner-set-24-pieces-home-kitchen-1 products/folding-bed-furniture-1
products/ghee-400-g-groceries-1 products/honey-500-g-groceries-1 products/kids-watch-watches-1 products/mustard-oil-1-l-groceries-1
products/poetry-anthology-books-1 products/pressure-cooker-5-l-home-kitchen-1 products/shoe-rack-furniture-1 products/wardrobe-2-door-furniture-1
categories/baby-kids categories/beauty categories/sports banners/hero-1
sellers/desk-setup-bd sellers/gadget-bazar sellers/rannaghor-store sellers/tant-ghar
`.split(/\s+/).filter(Boolean);

const removed = [];
for (const r of reject) {
  const f = path.join(root, `${r}.jpg`);
  if (fs.existsSync(f)) { fs.unlinkSync(f); removed.push(`${r}.jpg`); }
}

const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
const files = walk(root).filter((f) => /\.(jpe?g|png)$/i.test(f)).map((f) => "/images/" + path.relative(root, f).split(path.sep).join("/")).sort();
fs.writeFileSync(path.resolve("mock/photo-manifest.json"), JSON.stringify(files, null, 1) + "\n");

// keep CREDITS.md in sync
const cf = path.join(root, "CREDITS.md");
if (fs.existsSync(cf)) {
  const keep = fs.readFileSync(cf, "utf8").split("\n").filter((l) => { const m = /^- `([^`]+)`/.exec(l); return !m || files.includes("/images/" + m[1]); });
  fs.writeFileSync(cf, keep.join("\n"));
}
console.log(JSON.stringify({ removed: removed.length, photos: files.length }));
