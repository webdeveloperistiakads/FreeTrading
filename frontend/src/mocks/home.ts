import type { HomeSection, Locale, PaginationMeta, StoreSummary } from '@/types/api';
import { FLASH_ROWS, NEW_ARRIVAL_CODES, PRODUCT_ROWS, STORES } from '@/mocks/catalog';
import { BRANDS, CATEGORY_TILES, FAQS, HERO_BANNERS, PROMO_BANNERS, type Text } from '@/mocks/content';
import { CAMPAIGN_SLUG, allProducts, flashEndsAt, productsByCode, productsByTab } from '@/mocks/products';

const HERO_AUTOPLAY_MS = 6000;
const TAB_RAIL_SIZE = 8;
export const FEED_PAGE_SIZE = 12;

const pick = (text: Text, locale: Locale) => text[locale];

const TABS: { key: string; label: Text; filter: Parameters<typeof productsByTab>[0] }[] = [
  { key: 'all', label: { en: 'All', bn: 'সব' }, filter: null },
  { key: 'mobiles', label: { en: 'Mobiles', bn: 'মোবাইল' }, filter: 'mobiles' },
  { key: 'electronics', label: { en: 'Electronics', bn: 'ইলেকট্রনিক্স' }, filter: 'electronics' },
  { key: 'home-appliances', label: { en: 'Home & appliances', bn: 'হোম ও অ্যাপ্লায়েন্স' }, filter: 'home-appliances' },
  { key: 'fashion', label: { en: 'Fashion', bn: 'ফ্যাশন' }, filter: 'fashion' },
  { key: 'beauty', label: { en: 'Beauty', bn: 'বিউটি' }, filter: 'beauty' },
];

const FEATURED_STORES: StoreSummary[] = Object.values(STORES).map((store) => ({ ...store, logo: null }));

function pagination(perPage: number, total: number): PaginationMeta {
  return { current_page: 1, per_page: perPage, total, last_page: Math.ceil(total / perPage) };
}

export function homeSections(locale: Locale): HomeSection[] {
  const base = { title: null, subtitle: null };
  const flashCodes = FLASH_ROWS.map((row) => row.code);

  return [
    {
      ...base,
      id: 1,
      type: 'hero',
      config: { autoplay_ms: HERO_AUTOPLAY_MS },
      banners: HERO_BANNERS.map((banner) => banner(locale)),
    },
    {
      ...base,
      id: 2,
      type: 'html',
      title: pick({ en: 'Shop by category', bn: 'ক্যাটাগরি অনুযায়ী কেনাকাটা' }, locale),
      config: { block: 'category_shortcuts' },
      categories: CATEGORY_TILES.map((tile) => ({ ...tile, name: pick(tile.name, locale) })),
    },
    {
      ...base,
      id: 3,
      type: 'flash_sale',
      title: pick({ en: 'Flash sale', bn: 'ফ্ল্যাশ সেল' }, locale),
      config: { campaign_slug: CAMPAIGN_SLUG, ends_at: flashEndsAt() },
      products: productsByCode(flashCodes, locale),
    },
    {
      ...base,
      id: 4,
      type: 'banner_row',
      config: {},
      banners: PROMO_BANNERS.map((banner) => banner(locale)),
    },
    {
      ...base,
      id: 5,
      type: 'tabbed_rail',
      title: pick({ en: 'Best sellers this week', bn: 'এই সপ্তাহের সেরা বিক্রিত' }, locale),
      config: {},
      tabs: TABS.map((tab) => ({
        key: tab.key,
        label: pick(tab.label, locale),
        category_slug: tab.filter,
        products: tab.filter === null ? productsByTab(null, TAB_RAIL_SIZE, locale) : [],
      })),
    },
    {
      ...base,
      id: 6,
      type: 'store_rail',
      title: pick({ en: 'Featured stores', bn: 'ফিচার্ড স্টোর' }, locale),
      config: {},
      stores: FEATURED_STORES,
    },
    {
      ...base,
      id: 7,
      type: 'product_rail',
      title: pick({ en: 'New arrivals', bn: 'নতুন এসেছে' }, locale),
      config: { layout: 'rail', source: 'newest', per_page: NEW_ARRIVAL_CODES.length },
      products: productsByCode(NEW_ARRIVAL_CODES, locale),
      pagination: pagination(NEW_ARRIVAL_CODES.length, NEW_ARRIVAL_CODES.length),
    },
    {
      ...base,
      id: 8,
      type: 'brand_rail',
      title: pick({ en: 'Featured brands', bn: 'ফিচার্ড ব্র্যান্ড' }, locale),
      config: {},
      brands: BRANDS,
    },
    {
      ...base,
      id: 9,
      type: 'product_rail',
      title: pick({ en: 'Just for you', bn: 'আপনার জন্য' }, locale),
      config: { layout: 'grid', source: 'recommended', per_page: FEED_PAGE_SIZE },
      products: allProducts(locale).slice(0, FEED_PAGE_SIZE),
      pagination: pagination(FEED_PAGE_SIZE, PRODUCT_ROWS.length),
    },
    { ...base, id: 10, type: 'html', config: { block: 'seller_cta' } },
    {
      ...base,
      id: 11,
      type: 'faq',
      title: pick({ en: 'Questions before you order', bn: 'অর্ডারের আগে আপনার প্রশ্ন' }, locale),
      config: {},
      faqs: FAQS.map((faq) => ({
        id: faq.id,
        question: pick(faq.question, locale),
        answer: pick(faq.answer, locale),
      })),
    },
    { ...base, id: 12, type: 'html', config: { block: 'seo_text' } },
  ];
}

