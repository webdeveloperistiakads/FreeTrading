import type { SellerTier } from '@/types/api';

// Fixture source rows. Prices here are whole taka for readability; products.ts converts to poisha.

export type TabKey = 'mobiles' | 'electronics' | 'home-appliances' | 'fashion' | 'beauty' | 'groceries';

export interface StoreRow {
  slug: string;
  name: string;
  tier: SellerTier;
  products_count: number;
}

export const STORES = {
  dhanmondi: { slug: 'dhanmondi-electronics', name: 'Dhanmondi Electronics', tier: 'official', products_count: 214 },
  mirpur: { slug: 'mirpur-mobile-point', name: 'Mirpur Mobile Point', tier: 'verified', products_count: 96 },
  banani: { slug: 'banani-home-appliance', name: 'Banani Home Appliance', tier: 'official', products_count: 158 },
  rajshahi: { slug: 'rajshahi-silk-corner', name: 'Rajshahi Silk Corner', tier: 'verified', products_count: 73 },
  sylhet: { slug: 'sylhet-attar-ghor', name: 'Sylhet Attar Ghor', tier: 'verified', products_count: 41 },
  uttara: { slug: 'uttara-beauty-shelf', name: 'Uttara Beauty Shelf', tier: 'official', products_count: 127 },
  chattogram: { slug: 'chattogram-gadget-house', name: 'Chattogram Gadget House', tier: 'verified', products_count: 88 },
  bogura: { slug: 'bogura-bazar', name: 'Bogura Bazar', tier: 'verified', products_count: 62 },
} as const satisfies Record<string, StoreRow>;

export type StoreKey = keyof typeof STORES;

export interface ProductRow {
  code: string;
  slug: string;
  en: string;
  bn: string;
  price: number;
  compare: number | null;
  image: string;
  store: StoreKey;
  rating: [average: number, count: number];
  sold: number;
  tab: TabKey;
}

const row = (
  code: string,
  slug: string,
  en: string,
  bn: string,
  price: number,
  compare: number | null,
  image: string,
  store: StoreKey,
  rating: [number, number],
  sold: number,
  tab: TabKey,
): ProductRow => ({ code, slug, en, bn, price, compare, image, store, rating, sold, tab });

export const PRODUCT_ROWS: ProductRow[] = [
  row('k1a2', 'stainless-electric-kettle-1-8l', 'Stainless steel electric kettle, 1.8 litre', 'স্টেইনলেস স্টিল ইলেকট্রিক কেটলি, ১.৮ লিটার', 1290, 1950, 'kettle', 'banani', [4.6, 212], 1840, 'home-appliances'),
  row('f3b9', 'digital-air-fryer-5l', 'Digital air fryer with 8 presets, 5 litre', 'ডিজিটাল এয়ার ফ্রায়ার, ৮ প্রিসেট, ৫ লিটার', 7490, 11500, 'air-fryer', 'banani', [4.7, 96], 412, 'home-appliances'),
  row('c7d4', 'rechargeable-table-fan-12in', 'Rechargeable table fan with light, 12 inch', 'রিচার্জেবল টেবিল ফ্যান, লাইটসহ, ১২ ইঞ্চি', 3450, 4800, 'fan', 'dhanmondi', [4.5, 340], 2960, 'home-appliances'),
  row('r8e1', 'non-stick-rice-cooker-2-8l', 'Non-stick rice cooker with steamer, 2.8 litre', 'নন-স্টিক রাইস কুকার, স্টিমারসহ, ২.৮ লিটার', 2890, 3900, 'rice-cooker', 'banani', [4.6, 188], 1275, 'home-appliances'),
  row('b2c6', 'blender-grinder-3-in-1', 'Blender and grinder 3-in-1, 750 watt', 'ব্লেন্ডার ও গ্রাইন্ডার ৩-ইন-১, ৭৫০ ওয়াট', 3290, 4500, 'blender', 'dhanmondi', [4.4, 151], 980, 'home-appliances'),
  row('i5f7', 'dry-iron-1000w', 'Dry iron with non-stick plate, 1000 watt', 'ড্রাই আয়রন, নন-স্টিক প্লেট, ১০০০ ওয়াট', 990, 1450, 'iron', 'banani', [4.3, 89], 760, 'home-appliances'),
  row('n4a3', 'induction-cooker-2000w', 'Induction cooker with touch panel, 2000 watt', 'ইন্ডাকশন কুকার, টাচ প্যানেল, ২০০০ ওয়াট', 3790, 5200, 'induction', 'dhanmondi', [4.5, 124], 655, 'home-appliances'),
  row('l6g2', 'rechargeable-emergency-light', 'Rechargeable LED emergency light, 40 hours', 'রিচার্জেবল এলইডি ইমার্জেন্সি লাইট, ৪০ ঘণ্টা', 690, 990, 'light', 'chattogram', [4.4, 402], 3120, 'home-appliances'),
  row('s9h8', 'rechargeable-stand-fan-16in', 'Rechargeable stand fan with remote, 16 inch', 'রিচার্জেবল স্ট্যান্ড ফ্যান, রিমোটসহ, ১৬ ইঞ্চি', 6990, 8900, 'fan', 'dhanmondi', [4.6, 77], 318, 'home-appliances'),
  row('h1j5', 'room-heater-2000w', 'Fan room heater with thermostat, 2000 watt', 'ফ্যান রুম হিটার, থার্মোস্ট্যাটসহ, ২০০০ ওয়াট', 2490, 3400, 'heater', 'banani', [4.2, 58], 274, 'home-appliances'),
  row('m3k9', 'microwave-oven-20l', 'Microwave oven with grill, 20 litre', 'মাইক্রোওয়েভ ওভেন, গ্রিলসহ, ২০ লিটার', 9490, 12500, 'microwave', 'banani', [4.7, 63], 201, 'home-appliances'),
  row('w7m4', 'water-filter-14l', 'Five-stage water filter, 14 litre', 'পাঁচ ধাপের ওয়াটার ফিল্টার, ১৪ লিটার', 2190, 2950, 'filter', 'bogura', [4.5, 110], 533, 'home-appliances'),

  row('p2n6', 'dual-sim-feature-phone', 'Dual-SIM feature phone with torch and FM radio', 'ডুয়াল সিম ফিচার ফোন, টর্চ ও এফএম রেডিওসহ', 1190, 1490, 'phone', 'mirpur', [4.3, 520], 4410, 'mobiles'),
  row('q9p1', 'big-battery-feature-phone', 'Feature phone with 3000 mAh battery', 'ফিচার ফোন, ৩০০০ এমএএইচ ব্যাটারি', 1590, 1990, 'phone', 'mirpur', [4.4, 286], 2305, 'mobiles'),
  row('t4r8', 'smartphone-6gb-128gb', 'Smartphone 6 GB / 128 GB with 50 MP camera', 'স্মার্টফোন ৬ জিবি / ১২৮ জিবি, ৫০ এমপি ক্যামেরা', 15990, 18500, 'phone', 'mirpur', [4.6, 174], 690, 'mobiles'),
  row('u6s3', 'smartphone-4gb-64gb', 'Smartphone 4 GB / 64 GB with 5000 mAh battery', 'স্মার্টফোন ৪ জিবি / ৬৪ জিবি, ৫০০০ এমএএইচ ব্যাটারি', 10490, 12000, 'phone', 'chattogram', [4.5, 203], 845, 'mobiles'),
  row('v1t7', 'power-bank-20000mah', 'Fast-charging power bank, 20000 mAh', 'ফাস্ট চার্জিং পাওয়ার ব্যাংক, ২০০০০ এমএএইচ', 1890, 2800, 'power-bank', 'chattogram', [4.6, 610], 3890, 'mobiles'),
  row('x5u2', 'power-bank-10000mah-slim', 'Slim power bank with two outputs, 10000 mAh', 'স্লিম পাওয়ার ব্যাংক, দুটি আউটপুট, ১০০০০ এমএএইচ', 1090, 1600, 'power-bank', 'mirpur', [4.4, 355], 2240, 'mobiles'),
  row('y8v4', 'fast-charger-33w', '33 watt fast charger with Type-C cable', '৩৩ ওয়াট ফাস্ট চার্জার, টাইপ-সি কেবলসহ', 650, 950, 'charger', 'mirpur', [4.3, 268], 1960, 'mobiles'),
  row('z3w9', 'phone-tripod-stand', 'Foldable phone tripod with Bluetooth remote', 'ফোল্ডেবল ফোন ট্রাইপড, ব্লুটুথ রিমোটসহ', 790, 1200, 'tripod', 'chattogram', [4.2, 94], 512, 'mobiles'),

  row('a6x1', 'wireless-earbuds-anc', 'Wireless earbuds with noise cancelling', 'ওয়্যারলেস ইয়ারবাড, নয়েজ ক্যান্সেলিংসহ', 2190, 3500, 'earbuds', 'chattogram', [4.5, 433], 2780, 'electronics'),
  row('d9y5', 'wireless-earbuds-basic', 'Wireless earbuds with 30-hour battery', 'ওয়্যারলেস ইয়ারবাড, ৩০ ঘণ্টা ব্যাটারি', 1190, 1800, 'earbuds', 'mirpur', [4.3, 389], 3015, 'electronics'),
  row('e2z7', 'smart-watch-bluetooth-calling', 'Smart watch with Bluetooth calling', 'স্মার্ট ওয়াচ, ব্লুটুথ কলিংসহ', 2450, 3900, 'smart-watch', 'chattogram', [4.4, 247], 1320, 'electronics'),
  row('g7a4', 'led-tv-43in', 'Smart LED TV, 43 inch full HD', 'স্মার্ট এলইডি টিভি, ৪৩ ইঞ্চি ফুল এইচডি', 32900, 38500, 'tv', 'dhanmondi', [4.6, 52], 143, 'electronics'),
  row('j4b8', 'led-tv-32in', 'LED TV with USB and HDMI, 32 inch', 'এলইডি টিভি, ইউএসবি ও এইচডিএমআইসহ, ৩২ ইঞ্চি', 15900, 18900, 'tv', 'dhanmondi', [4.5, 86], 298, 'electronics'),
  row('o5c2', 'portable-bluetooth-speaker', 'Portable Bluetooth speaker, 20 watt', 'পোর্টেবল ব্লুটুথ স্পিকার, ২০ ওয়াট', 1790, 2600, 'speaker', 'chattogram', [4.4, 158], 872, 'electronics'),
  row('a1d6', 'wifi-router-dual-band', 'Dual-band Wi-Fi router, 1200 Mbps', 'ডুয়াল ব্যান্ড ওয়াই-ফাই রাউটার, ১২০০ এমবিপিএস', 2290, 2990, 'router', 'dhanmondi', [4.5, 141], 684, 'electronics'),
  row('b6e3', 'wireless-keyboard-mouse', 'Wireless keyboard and mouse combo', 'ওয়্যারলেস কিবোর্ড ও মাউস কম্বো', 1190, 1750, 'keyboard', 'chattogram', [4.3, 119], 941, 'electronics'),
  row('c4f9', 'laptop-14in-8gb-512gb', 'Laptop 14 inch, 8 GB / 512 GB SSD', 'ল্যাপটপ ১৪ ইঞ্চি, ৮ জিবি / ৫১২ জিবি এসএসডি', 48900, 54900, 'laptop', 'dhanmondi', [4.6, 38], 96, 'electronics'),
  row('d8g1', 'ips-backup-600va', 'Home IPS backup with battery, 600 VA', 'হোম আইপিএস ব্যাকআপ, ব্যাটারিসহ, ৬০০ ভিএ', 13900, 16500, 'ips', 'dhanmondi', [4.5, 71], 226, 'electronics'),

  row('f1h4', 'cotton-panjabi-men', "Men's cotton panjabi with embroidered neck", 'ছেলেদের সুতি পাঞ্জাবি, গলায় এমব্রয়ডারি', 1450, 2200, 'panjabi', 'rajshahi', [4.7, 264], 1580, 'fashion'),
  row('h7i2', 'silk-panjabi-rajshahi', 'Rajshahi silk panjabi for men', 'রাজশাহী সিল্ক পাঞ্জাবি, ছেলেদের জন্য', 3290, 4500, 'panjabi', 'rajshahi', [4.8, 121], 603, 'fashion'),
  row('k5j8', 'cotton-three-piece-unstitched', 'Unstitched cotton three-piece with printed dupatta', 'আনস্টিচড সুতি থ্রি-পিস, প্রিন্টেড ওড়নাসহ', 1690, 2500, 'three-piece', 'rajshahi', [4.6, 298], 1745, 'fashion'),
  row('m2k6', 'lawn-three-piece-stitched', 'Stitched lawn three-piece, all sizes', 'স্টিচড লন থ্রি-পিস, সব সাইজ', 2390, 3200, 'three-piece', 'rajshahi', [4.5, 142], 830, 'fashion'),
  row('n9l3', 'tangail-cotton-saree', 'Tangail cotton saree with blouse piece', 'টাঙ্গাইল সুতি শাড়ি, ব্লাউজ পিসসহ', 1890, 2600, 'saree', 'rajshahi', [4.7, 176], 924, 'fashion'),
  row('p6m7', 'jamdani-saree', 'Handwoven Jamdani saree', 'হাতে বোনা জামদানি শাড়ি', 7900, 9500, 'saree', 'rajshahi', [4.9, 44], 118, 'fashion'),
  row('r3n1', 'men-formal-leather-shoes', "Men's leather formal shoes", 'ছেলেদের চামড়ার ফর্মাল জুতা', 2690, 3800, 'shoes', 'bogura', [4.4, 133], 702, 'fashion'),
  row('s8o5', 'women-sandal-comfort', "Women's comfort sandals", 'মেয়েদের কমফোর্ট স্যান্ডেল', 990, 1400, 'shoes', 'bogura', [4.3, 97], 648, 'fashion'),
  row('t2p9', 'winter-hoodie-men', "Men's fleece hoodie for winter", 'ছেলেদের ফ্লিস হুডি, শীতের জন্য', 1290, 1900, 'hoodie', 'bogura', [4.5, 81], 437, 'fashion'),
  row('u7q4', 'kashmiri-shawl-women', "Women's soft winter shawl", 'মেয়েদের নরম শীতের শাল', 1490, 2100, 'shawl', 'rajshahi', [4.6, 69], 351, 'fashion'),
  row('v3r6', 'leather-wallet-men', "Men's genuine leather wallet", 'ছেলেদের আসল চামড়ার ওয়ালেট', 690, 1100, 'wallet', 'bogura', [4.4, 156], 1120, 'fashion'),
  row('w8s2', 'office-backpack-laptop', 'Water-resistant laptop backpack', 'পানিরোধী ল্যাপটপ ব্যাকপ্যাক', 1590, 2300, 'bag', 'bogura', [4.5, 104], 766, 'fashion'),

  row('y4t8', 'attar-oud-12ml', 'Oud attar, alcohol free, 12 ml', 'উদ আতর, অ্যালকোহলমুক্ত, ১২ মিলি', 850, 1250, 'attar', 'sylhet', [4.8, 188], 1210, 'beauty'),
  row('z9u3', 'attar-rose-6ml', 'Rose attar, alcohol free, 6 ml', 'গোলাপ আতর, অ্যালকোহলমুক্ত, ৬ মিলি', 390, 550, 'attar', 'sylhet', [4.6, 143], 1490, 'beauty'),
  row('a5v7', 'attar-gift-box-set', 'Attar gift box, set of 4', 'আতর গিফট বক্স, ৪টির সেট', 1890, 2500, 'attar', 'sylhet', [4.7, 62], 286, 'beauty'),
  row('b1w4', 'vitamin-c-face-serum', 'Vitamin C face serum, 30 ml', 'ভিটামিন সি ফেস সিরাম, ৩০ মিলি', 790, 1200, 'serum', 'uttara', [4.5, 231], 1680, 'beauty'),
  row('c8x6', 'sunscreen-spf50', 'Daily sunscreen SPF 50, 50 ml', 'ডেইলি সানস্ক্রিন এসপিএফ ৫০, ৫০ মিলি', 690, 950, 'serum', 'uttara', [4.6, 207], 1395, 'beauty'),
  row('d3y9', 'herbal-shampoo-400ml', 'Herbal shampoo with bhringraj, 400 ml', 'হার্বাল শ্যাম্পু, ভৃঙ্গরাজসহ, ৪০০ মিলি', 450, 620, 'shampoo', 'uttara', [4.3, 164], 1540, 'beauty'),
  row('e7z1', 'matte-lipstick-set', 'Matte lipstick set, 6 shades', 'ম্যাট লিপস্টিক সেট, ৬ শেড', 690, 1100, 'lipstick', 'uttara', [4.4, 129], 1012, 'beauty'),
  row('g2a5', 'hair-dryer-1800w', 'Hair dryer with two speeds, 1800 watt', 'হেয়ার ড্রায়ার, দুই গতি, ১৮০০ ওয়াট', 1290, 1850, 'hair-dryer', 'uttara', [4.4, 92], 571, 'beauty'),

  row('h6b2', 'miniket-rice-25kg', 'Miniket rice, 25 kg bag', 'মিনিকেট চাল, ২৫ কেজি বস্তা', 1980, 2150, 'rice', 'bogura', [4.6, 318], 2640, 'groceries'),
  row('j1c8', 'chinigura-rice-5kg', 'Chinigura aromatic rice, 5 kg', 'চিনিগুঁড়া সুগন্ধি চাল, ৫ কেজি', 790, 900, 'rice', 'bogura', [4.7, 245], 1985, 'groceries'),
  row('k8d3', 'soybean-oil-5l', 'Fortified soybean oil, 5 litre', 'ফর্টিফাইড সয়াবিন তেল, ৫ লিটার', 880, 960, 'oil', 'bogura', [4.5, 412], 4120, 'groceries'),
  row('m4e7', 'mustard-oil-1l', 'Cold-pressed mustard oil, 1 litre', 'কোল্ড প্রেসড সরিষার তেল, ১ লিটার', 390, 450, 'oil', 'bogura', [4.8, 189], 1375, 'groceries'),
  row('p9f2', 'sylhet-tea-500g', 'Sylhet black tea, 500 g', 'সিলেটের কালো চা, ৫০০ গ্রাম', 320, 420, 'tea', 'sylhet', [4.7, 276], 2210, 'groceries'),
  row('q5g6', 'sundarban-honey-1kg', 'Sundarban natural honey, 1 kg', 'সুন্দরবনের প্রাকৃতিক মধু, ১ কেজি', 990, 1300, 'honey', 'bogura', [4.6, 158], 980, 'groceries'),
  row('r1h9', 'mixed-nuts-500g', 'Roasted mixed nuts, 500 g', 'রোস্টেড মিক্সড নাটস, ৫০০ গ্রাম', 720, 980, 'nuts', 'bogura', [0, 0], 0, 'groceries'),
  row('s6i4', 'kitchen-knife-set', 'Stainless kitchen knife set, 6 pieces', 'স্টেইনলেস কিচেন নাইফ সেট, ৬ পিস', 890, 1400, 'knife', 'banani', [0, 0], 0, 'home-appliances'),
  row('t3j7', 'gaming-mouse-rgb', 'Wired gaming mouse with 6 buttons', 'তারযুক্ত গেমিং মাউস, ৬ বাটন', 750, 1100, 'keyboard', 'chattogram', [0, 0], 0, 'electronics'),
  row('u9k2', 'embroidered-kurti-women', "Women's embroidered cotton kurti", 'মেয়েদের এমব্রয়ডারি করা সুতি কুর্তি', 1190, 1700, 'three-piece', 'rajshahi', [0, 0], 0, 'fashion'),
];

/** Shelf order for the fixture sections; codes refer to PRODUCT_ROWS. */
export const FLASH_ROWS: { code: string; stock_cap: number; sold: number; flash_price: number }[] = [
  { code: 'k1a2', stock_cap: 50, sold: 38, flash_price: 990 },
  { code: 'v1t7', stock_cap: 80, sold: 61, flash_price: 1390 },
  { code: 'c7d4', stock_cap: 40, sold: 18, flash_price: 2790 },
  { code: 'a6x1', stock_cap: 60, sold: 52, flash_price: 1490 },
  { code: 'r8e1', stock_cap: 30, sold: 9, flash_price: 2290 },
  { code: 'f1h4', stock_cap: 45, sold: 27, flash_price: 1090 },
  { code: 'p2n6', stock_cap: 100, sold: 74, flash_price: 990 },
  { code: 'f3b9', stock_cap: 20, sold: 13, flash_price: 5990 },
  { code: 'y4t8', stock_cap: 40, sold: 11, flash_price: 590 },
  { code: 'e2z7', stock_cap: 35, sold: 22, flash_price: 1790 },
];

export const NEW_ARRIVAL_CODES = ['r1h9', 's6i4', 't3j7', 'u9k2', 'h1j5', 'u7q4', 't2p9', 'a5v7', 'd8g1', 'w7m4'];

