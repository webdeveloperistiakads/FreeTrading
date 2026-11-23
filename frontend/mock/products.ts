import type { Product, Tint } from "@/types";
import { photo, photos } from "./photos";
import { medicineProducts } from "./medicines";

type Seed = Omit<Product, "id" | "questionCount" | "createdAt" | "cod" | "returnDays" | "tint" | "icon"> &
  Partial<Pick<Product, "returnDays" | "tint" | "icon">>;

const seeds: Seed[] = [
  {
    slug: "wireless-earbuds-active-noise-cancelling",
    title: "Wireless earbuds with active noise cancelling, 30-hour battery",
    categorySlug: "electronics",
    subcategory: "Audio",
    sellerSlug: "sound-corner",
    price: 1290,
    oldPrice: 2150,
    rating: 4.7,
    reviewCount: 128,
    tint: "sky",
    icon: "headphones",
    variants: [
      { id: "midnight-black", label: "Midnight black", swatch: "#15181d" },
      { id: "pearl-white", label: "Pearl white", swatch: "#f3f1ec" },
      { id: "ocean-blue", label: "Ocean blue", swatch: "#2f6fb5" },
    ],
    about: [
      "Active noise cancelling for buses, offices and busy roads",
      "Up to 30 hours with the charging case; 10 minutes of charging gives 2 hours of play",
      "Touch controls for calls, music and voice assistant",
      "Water-resistant for rain and workouts",
    ],
    specs: [
      { label: "Bluetooth", value: "5.3" },
      { label: "Battery", value: "7 h / 30 h" },
      { label: "Charging", value: "USB Type-C" },
      { label: "Water resistance", value: "IPX5" },
      { label: "Noise cancelling", value: "Active, up to 35 dB" },
      { label: "In the box", value: "Earbuds, case, cable, 3 ear-tip sizes" },
    ],
    flash: { sold: 86, left: 14, maxPerOrder: 3 },
  },
  { slug: "smart-watch-1-85-heart-rate", title: 'Smart watch 1.85" display, heart-rate monitor', categorySlug: "watches", sellerSlug: "gadget-bazar", price: 1990, oldPrice: 3200, rating: 4.5, reviewCount: 142, tint: "lavender", icon: "watch", flash: { sold: 61, left: 39, maxPerOrder: 2 } },
  { slug: "cotton-panjabi-embroidered-collar", title: "Cotton panjabi, embroidered collar", categorySlug: "fashion", sellerSlug: "tant-ghar", price: 1450, oldPrice: 2100, rating: 4.6, reviewCount: 187, tint: "pink", icon: "shirt", flash: { sold: 72, left: 28, maxPerOrder: 3 } },
  { slug: "electric-kettle-1-8l-steel", title: "Electric kettle 1.8 L, stainless steel", categorySlug: "home-kitchen", sellerSlug: "rannaghor-store", price: 1150, oldPrice: 1650, rating: 4.7, reviewCount: 233, tint: "mint", icon: "cooking-pot", flash: { sold: 54, left: 46, maxPerOrder: 3 } },
  { slug: "laptop-backpack-25l", title: "Laptop backpack, water-resistant, 25 L", categorySlug: "bags-shoes", sellerSlug: "chamra-house", price: 1690, oldPrice: 2600, rating: 4.5, reviewCount: 119, tint: "sand", icon: "backpack", flash: { sold: 68, left: 32, maxPerOrder: 2 } },
  { slug: "power-bank-20000-22w", title: "Power bank 20,000 mAh, 22.5 W fast charge", categorySlug: "electronics", sellerSlug: "gadget-bazar", price: 1590, oldPrice: 2290, rating: 4.6, reviewCount: 264, tint: "peach", icon: "battery-charging", flash: { sold: 90, left: 10, maxPerOrder: 2 } },
  { slug: "bluetooth-speaker-20w-waterproof", title: "Bluetooth speaker 20 W, waterproof", categorySlug: "electronics", sellerSlug: "sound-corner", price: 2450, oldPrice: 3300, rating: 4.7, reviewCount: 312, tint: "sky", icon: "speaker" },
  { slug: "womens-cotton-three-piece", title: "Women's cotton three-piece, unstitched", categorySlug: "fashion", sellerSlug: "tant-ghar", price: 1850, oldPrice: 2400, rating: 4.6, reviewCount: 204, tint: "pink", icon: "shirt" },
  { slug: "non-stick-fry-pan-set-3pc", title: "Non-stick fry pan set, 3 pieces", categorySlug: "home-kitchen", sellerSlug: "rannaghor-store", price: 2190, oldPrice: 2950, rating: 4.8, reviewCount: 167, tint: "mint", icon: "soup" },
  { slug: "action-camera-4k-waterproof", title: "Action camera 4K with waterproof case", categorySlug: "electronics", sellerSlug: "gadget-bazar", price: 4990, oldPrice: 6800, rating: 4.5, reviewCount: 98, tint: "sky", icon: "camera" },
  { slug: "vitamin-c-face-serum-30ml", title: "Vitamin C face serum, 30 ml", categorySlug: "beauty", sellerSlug: "glow-mart", price: 690, oldPrice: 950, rating: 4.6, reviewCount: 421, returnDays: 3, tint: "pink", icon: "sparkles" },
  { slug: "mens-leather-wallet-rfid", title: "Men's leather wallet, RFID-blocking", categorySlug: "bags-shoes", sellerSlug: "chamra-house", price: 850, oldPrice: 1200, rating: 4.4, reviewCount: 133, tint: "sand", icon: "wallet" },
  { slug: "laptop-stand-aluminium-adjustable", title: "Laptop stand, aluminium, adjustable", categorySlug: "electronics", sellerSlug: "desk-setup-bd", price: 1350, oldPrice: 1900, rating: 4.7, reviewCount: 89, tint: "lavender", icon: "monitor" },
  { slug: "cotton-bedsheet-set-king", title: "Cotton bedsheet set, king size", categorySlug: "home-kitchen", sellerSlug: "ghor-sajano", price: 1990, oldPrice: 2700, rating: 4.5, reviewCount: 256, tint: "peach", icon: "bed" },
  { slug: "hair-dryer-2000w-diffuser", title: "Hair dryer 2000 W with diffuser", categorySlug: "beauty", sellerSlug: "glow-mart", price: 1750, oldPrice: 2300, rating: 4.3, reviewCount: 74, tint: "pink", icon: "wind" },
  { slug: "rice-cooker-1-8l-keep-warm", title: "Rice cooker 1.8 L, keep-warm", categorySlug: "home-kitchen", sellerSlug: "rannaghor-store", price: 2650, oldPrice: 3400, rating: 4.8, reviewCount: 389, tint: "mint", icon: "cooking-pot" },
  { slug: "neckband-earphones", title: "Neckband earphones", categorySlug: "electronics", sellerSlug: "sound-corner", price: 890, rating: 4.4, reviewCount: 96, tint: "sky", icon: "headphones" },
  { slug: "lavalier-microphone-kit", title: "Lavalier microphone kit", categorySlug: "electronics", sellerSlug: "sound-corner", price: 1150, rating: 4.5, reviewCount: 61, tint: "sky", icon: "mic" },
  { slug: "earbud-case-silicone", title: "Earbud case, silicone", categorySlug: "electronics", sellerSlug: "sound-corner", price: 290, oldPrice: 290, rating: 4.3, reviewCount: 45, tint: "sky", icon: "headphones" },
];

// Filler so every category has at least 8 products. Names are generic on purpose.
const filler: Record<string, { sellers: string[]; tints: Tint[]; icon: string; items: string[] }> = {
  mobiles: { sellers: ["gadget-bazar", "sound-corner"], tints: ["peach", "sky"], icon: "smartphone", items: ["Smartphone 6 GB / 128 GB", "Smartphone 8 GB / 256 GB", "Feature phone, dual SIM", "Tempered glass pack", "Phone back cover", "Fast charger 33 W", "Wireless charging pad", "Phone tripod stand"] },
  fashion: { sellers: ["tant-ghar"], tints: ["pink", "peach"], icon: "shirt", items: ["Men's polo shirt", "Women's kurti, printed", "Cotton lungi", "Denim jeans, slim fit", "Girls' frock", "Silk scarf", "Leather belt", "Winter hoodie"] },
  "bags-shoes": { sellers: ["chamra-house"], tints: ["sand", "peach"], icon: "backpack", items: ["Ladies' handbag", "Men's loafers", "Running shoes", "Travel duffel bag", "Sandals, leather", "School bag", "Crossbody bag", "Sneakers, canvas"] },
  "home-kitchen": { sellers: ["rannaghor-store", "ghor-sajano"], tints: ["mint", "sand"], icon: "cooking-pot", items: ["Blender 600 W", "Glass storage jar set", "Dinner set, 24 pieces", "Pressure cooker 5 L", "Cutlery set", "Bath towel pair"] },
  furniture: { sellers: ["ghor-sajano", "desk-setup-bd"], tints: ["lavender", "sand"], icon: "sofa", items: ["Study table, wood", "Office chair, mesh", "Bookshelf, 5 tier", "Shoe rack", "Folding bed", "Wardrobe, 2 door", "Side table", "Bean bag"] },
  beauty: { sellers: ["glow-mart"], tints: ["pink", "peach"], icon: "sparkles", items: ["Sunscreen SPF 50", "Matte lipstick", "Hair oil 200 ml", "Face wash 100 ml", "Perfume 50 ml", "Beard trimmer"] },
  groceries: { sellers: ["rannaghor-store"], tints: ["mint", "sand"], icon: "apple", items: ["Miniket rice 5 kg", "Mustard oil 1 L", "Tea leaves 500 g", "Honey 500 g", "Dates, 1 kg", "Lentils 2 kg", "Spice mix pack", "Ghee 400 g"] },
  watches: { sellers: ["gadget-bazar"], tints: ["lavender", "sky"], icon: "watch", items: ["Men's analog watch", "Women's bracelet watch", "Digital sports watch", "Smart band 7", "Kids' watch", "Watch strap, silicone", "Couple watch set"] },
  sports: { sellers: ["desk-setup-bd", "gadget-bazar"], tints: ["sky", "mint"], icon: "dumbbell", items: ["Yoga mat 6 mm", "Dumbbell pair 10 kg", "Football, size 5", "Badminton set", "Skipping rope", "Cricket bat", "Resistance bands", "Water bottle 1 L"] },
  books: { sellers: ["desk-setup-bd"], tints: ["sand", "lavender"], icon: "book-open", items: ["Bangla novel collection", "English grammar guide", "Programming basics", "Children's story book", "Notebook set, 5 pack", "Pen set", "Poetry anthology", "Dictionary"] },
  "baby-kids": { sellers: ["ghor-sajano", "glow-mart"], tints: ["peach", "pink"], icon: "baby", items: ["Baby lotion 200 ml", "Diaper pack, M", "Feeding bottle", "Soft toy", "Building blocks", "Baby blanket", "Stroller, foldable", "Kids' lunch box"] },
};

const slugify = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");

function build(): Product[] {
  const out: Product[] = [];
  let n = 0;
  const mk = (s: Seed): Product => {
    n += 1;
    return {
      id: `p${n}`,
      questionCount: s.slug.startsWith("wireless-earbuds") ? 14 : (n * 3) % 9,
      createdAt: new Date(Date.UTC(2026, 10, 9) - n * 86400000).toISOString(),
      cod: true,
      returnDays: 7,
      tint: "sky",
      icon: "package",
      ...s,
    };
  };
  for (const s of seeds) out.push(mk(s));
  for (const [cat, cfg] of Object.entries(filler)) {
    const have = out.filter((p) => p.categorySlug === cat).length;
    const need = Math.max(0, 8 - have);
    cfg.items.slice(0, Math.max(need, 0)).forEach((title, i) => {
      const price = 350 + ((i * 337 + cat.length * 91) % 2400);
      const off = [0.18, 0.22, 0.26, 0.3, 0.15][i % 5] ?? 0.2;
      out.push(
        mk({
          slug: `${slugify(title)}-${cat}`,
          title,
          categorySlug: cat,
          sellerSlug: cfg.sellers[i % cfg.sellers.length] ?? "sound-corner",
          price: Math.round(price / 10) * 10,
          oldPrice: Math.round(price / (1 - off) / 10) * 10,
          rating: Math.round((4.2 + ((i * 7) % 6) / 10) * 10) / 10,
          reviewCount: 30 + ((i * 53) % 260),
          returnDays: i % 5 === 3 ? 3 : 7,
          tint: cfg.tints[i % cfg.tints.length] ?? "sand",
          icon: cfg.icon,
        }),
      );
    });
  }
  return out;
}

// Photo file names (public/images/products). Named products use short names with 3 photos each;
// all other products use "<slug>-1.jpg". See scripts/download-images.mjs and public/images/CREDITS.md.
const photoBase: Record<string, string> = {
  "wireless-earbuds-active-noise-cancelling": "wireless-earbuds",
  "smart-watch-1-85-heart-rate": "smart-watch",
  "cotton-panjabi-embroidered-collar": "cotton-panjabi",
  "electric-kettle-1-8l-steel": "electric-kettle",
  "laptop-backpack-25l": "laptop-backpack",
  "power-bank-20000-22w": "power-bank",
  "bluetooth-speaker-20w-waterproof": "bluetooth-speaker",
  "womens-cotton-three-piece": "three-piece",
  "non-stick-fry-pan-set-3pc": "fry-pan-set",
  "action-camera-4k-waterproof": "action-camera",
  "vitamin-c-face-serum-30ml": "vitamin-c-serum",
  "mens-leather-wallet-rfid": "leather-wallet",
  "laptop-stand-aluminium-adjustable": "laptop-stand",
  "cotton-bedsheet-set-king": "bedsheet-set",
  "hair-dryer-2000w-diffuser": "hair-dryer",
  "rice-cooker-1-8l-keep-warm": "rice-cooker",
  "neckband-earphones": "neckband-earphones",
  "lavalier-microphone-kit": "lavalier-mic",
  "earbud-case-silicone": "earbud-case",
};
const singlePhoto = new Set(["neckband-earphones", "lavalier-microphone-kit", "earbud-case-silicone"]);

function withPhotos(p: Product): Product {
  const base = photoBase[p.slug];
  const dir = "/images/products";
  if (!base) return { ...p, images: photos([`${dir}/${p.slug}-1.jpg`]) };
  const count = singlePhoto.has(p.slug) ? 1 : 3;
  const images = photos(Array.from({ length: count }, (_, i) => `${dir}/${base}-${i + 1}.jpg`));
  const variantImg: Record<string, string | undefined> = { "pearl-white": photo(`${dir}/${base}-white.jpg`), "ocean-blue": photo(`${dir}/${base}-blue.jpg`) };
  return {
    ...p,
    images,
    variants: p.variants?.map((v) => ({ ...v, image: variantImg[v.id] ?? images[0] })),
  };
}

export const products: Product[] = [...build().map(withPhotos), ...medicineProducts];
