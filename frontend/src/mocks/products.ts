import type { Locale, ProductSummary, ZoneCode } from '@/types/api';
import { DEFAULT_ZONE } from '@/lib/constants';
import { FLASH_ROWS, PRODUCT_ROWS, STORES, type ProductRow } from '@/mocks/catalog';
import { ZONES } from '@/mocks/content';

const POISHA = 100;
const MIN_SHOWN_DISCOUNT = 5; // business-rule.md §3: hide discounts under 5%.
const FLASH_WINDOW_MS = 6 * 60 * 60 * 1000;
const DHAKA_OFFSET_MS = 6 * 60 * 60 * 1000;

export const CAMPAIGN_SLUG = 'flash-november';

/**
 * Six hours from build time, then the next six-hour window. The fixture rolls forward so a deployed mock
 * site does not lose its flash sale after an afternoon.
 */
export function flashEndsAt(now = Date.now()): string {
  const build = Number(process.env.NEXT_PUBLIC_BUILD_TIME ?? now);
  const windows = Math.max(1, Math.ceil((now - build) / FLASH_WINDOW_MS));
  const end = new Date(build + windows * FLASH_WINDOW_MS);
  return `${new Date(end.getTime() + DHAKA_OFFSET_MS).toISOString().slice(0, 19)}+06:00`;
}

function discount(price: number, compare: number | null): number | null {
  if (compare === null || compare <= price) return null;
  const value = Math.round(((compare - price) / compare) * 100);
  return value < MIN_SHOWN_DISCOUNT ? null : value;
}

function toSummary(row: ProductRow, locale: Locale, zone: ZoneCode): ProductSummary {
  const index = PRODUCT_ROWS.indexOf(row);
  const image = `/images/placeholders/product-${row.image}.svg`;
  const store = STORES[row.store];
  const zoneRow = ZONES.find((item) => item.code === zone) ?? ZONES[0]!;
  const flash = FLASH_ROWS.find((item) => item.code === row.code);
  const price = flash?.flash_price ?? row.price;

  return {
    id: 800 + index,
    slug: `${row.slug}-${row.code}`,
    title: row[locale],
    image: { sm: image, md: image, blur: '' },
    price: price * POISHA,
    compare_price: row.compare === null ? null : row.compare * POISHA,
    discount_percent: discount(price, row.compare),
    rating: { average: row.rating[0], count: row.rating[1] },
    sold_count: row.sold,
    in_stock: true,
    store: { slug: store.slug, name: store.name, tier: store.tier },
    campaign: flash
      ? { slug: CAMPAIGN_SLUG, stock_cap: flash.stock_cap, sold: flash.sold, ends_at: flashEndsAt() }
      : null,
    delivery: { fee_amount: zoneRow.fee_amount, eta_text: zoneRow.eta_text[locale] },
  };
}

export function allProducts(locale: Locale, zone: ZoneCode = DEFAULT_ZONE): ProductSummary[] {
  return PRODUCT_ROWS.map((row) => toSummary(row, locale, zone));
}

export function productsByCode(codes: string[], locale: Locale): ProductSummary[] {
  return codes.flatMap((code) => {
    const row = PRODUCT_ROWS.find((item) => item.code === code);
    return row ? [toSummary(row, locale, DEFAULT_ZONE)] : [];
  });
}

export function productsByTab(
  tab: ProductRow['tab'] | null,
  limit: number,
  locale: Locale,
  zone: ZoneCode = DEFAULT_ZONE,
): ProductSummary[] {
  return PRODUCT_ROWS.filter((row) => tab === null || row.tab === tab)
    .sort((a, b) => b.sold - a.sold)
    .slice(0, limit)
    .map((row) => toSummary(row, locale, zone));
}

