import type { ApiEnvelope, Locale, MenuNode, PaginationMeta, ZoneCode } from '@/types/api';
import { ApiError } from '@/lib/api-client';
import { DEFAULT_ZONE } from '@/lib/constants';
import type { TabKey } from '@/mocks/catalog';
import { MENU, SETTINGS, ZONES } from '@/mocks/content';
import { FEED_PAGE_SIZE, homeSections } from '@/mocks/home';
import { allProducts, productsByTab } from '@/mocks/products';

interface MockOptions {
  locale: Locale;
  params?: Record<string, string | number>;
  zone?: string;
}

const CATEGORY_PRODUCTS = /^\/categories\/([a-z-]+)\/products$/;

function zoneOf(options: MockOptions): ZoneCode {
  return (options.zone as ZoneCode | undefined) ?? DEFAULT_ZONE;
}

function menu(locale: Locale): MenuNode[] {
  return MENU.map((node) => ({
    slug: node.slug,
    name: node.name[locale],
    children: node.children.map((child) => ({ slug: child.slug, name: child.name[locale] })),
  }));
}

function zones(locale: Locale) {
  return ZONES.map((zone) => ({ ...zone, name: zone.name[locale], eta_text: zone.eta_text[locale] }));
}

function products(options: MockOptions) {
  const page = Number(options.params?.page ?? 1);
  const perPage = Number(options.params?.per_page ?? FEED_PAGE_SIZE);
  const rows = allProducts(options.locale, zoneOf(options));
  const meta: PaginationMeta = {
    current_page: page,
    per_page: perPage,
    total: rows.length,
    last_page: Math.ceil(rows.length / perPage),
  };
  return { data: rows.slice((page - 1) * perPage, page * perPage), meta };
}

/** Answers the endpoints the homepage uses with the same envelope as api.md §2. */
export async function mockGet<T, M>(path: string, options: MockOptions): Promise<ApiEnvelope<T, M>> {
  const respond = (data: unknown, meta: unknown = {}) => ({ data, meta }) as ApiEnvelope<T, M>;

  switch (path) {
    case '/home':
      return respond(homeSections(options.locale));
    case '/menu':
      return respond(menu(options.locale));
    case '/zones':
      return respond(zones(options.locale));
    case '/settings/public':
      return respond(SETTINGS);
    case '/products': {
      const { data, meta } = products(options);
      return respond(data, meta);
    }
    default: {
      const category = path.match(CATEGORY_PRODUCTS)?.[1];
      if (!category) throw new ApiError(404, 'not_found', `No mock for ${path}`);
      const perPage = Number(options.params?.per_page ?? FEED_PAGE_SIZE);
      return respond(productsByTab(category as TabKey, perPage, options.locale, zoneOf(options)));
    }
  }
}

