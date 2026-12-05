// Turns the storefront's mock catalog (products, categories, sellers, banners, the 14 footer pages) into one JSON file
// the backend seed script reads: backend/scripts/data/catalog_seed.json.
//
//   node scripts/dump-catalog-seed.mjs
//
// Run it again after the mock data changes, then run `uv run python -m scripts.seed` in backend/.
import { build } from "esbuild";
import { mkdirSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const root = resolve(import.meta.dirname, "..");
const out = resolve(root, "../backend/scripts/data/catalog_seed.json");
const tmp = join(tmpdir(), `freya-seed-${process.pid}.mjs`);

await build({
  stdin: {
    resolveDir: root,
    sourcefile: "dump-entry.ts",
    loader: "ts",
    contents: `
      import { products } from "./mock/products";
      import categories from "./mock/categories.json";
      import sellers from "./mock/sellers.json";
      import banners from "./mock/banners.json";
      import manifest from "./mock/photo-manifest.json";
      import * as footer from "./src/lib/content/footer-pages";
      import { SITE_DOMAIN } from "./src/config/site-url";
      const have = new Set(manifest);
      const pages = Object.values(footer)
        .filter((v) => v && typeof v === "object" && v.meta && v.meta.path)
        .map((v) => ({ slug: v.meta.path.replace(/^\\//, ""), title: v.meta.title, body: JSON.parse(JSON.stringify(v)) }));
      export default {
        siteDomain: SITE_DOMAIN,
        categories,
        sellers,
        banners: banners.map((b, i) => ({ ...b, image: have.has("/images/banners/hero-" + (i + 1) + ".jpg") ? "/images/banners/hero-" + (i + 1) + ".jpg" : null })),
        products: JSON.parse(JSON.stringify(products)),
        pages,
        categoryImages: Object.fromEntries(categories.map((c) => [c.slug, have.has("/images/categories/" + c.slug + ".jpg") ? "/images/categories/" + c.slug + ".jpg" : null])),
        sellerImages: Object.fromEntries(sellers.map((s) => [s.slug, have.has("/images/sellers/" + s.slug + ".jpg") ? "/images/sellers/" + s.slug + ".jpg" : null])),
      };
    `,
  },
  bundle: true,
  platform: "node",
  format: "esm",
  outfile: tmp,
  alias: { "@": resolve(root, "src"), "@/mock": resolve(root, "mock") },
  logLevel: "error",
});

const data = (await import(pathToFileURL(tmp).href)).default;
rmSync(tmp, { force: true });
mkdirSync(resolve(out, ".."), { recursive: true });
// The domain is not stored: the backend seed puts the domain of its SITE_URL in place of the token.
const { siteDomain, ...seed } = data;
writeFileSync(out, JSON.stringify(seed, null, 1).replaceAll(siteDomain, "{SITE_DOMAIN}"));
console.log(`products ${data.products.length}, categories ${data.categories.length}, sellers ${data.sellers.length}, banners ${data.banners.length}, pages ${data.pages.length} -> ${out}`);
