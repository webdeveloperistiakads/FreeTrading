import type { Locale, ZoneCode } from '@/types/api';

export const LOCALES: readonly Locale[] = ['en', 'bn'];
export const DEFAULT_LOCALE: Locale = 'en';
export const DEFAULT_ZONE: ZoneCode = 'dhaka_inside';

export const ZONE_COOKIE = 'freya_zone';
export const LOCALE_COOKIE = 'NEXT_LOCALE';
export const COOKIE_MAX_AGE_SECONDS = 60 * 60 * 24 * 365;

export const CART_STORAGE_KEY = 'freya-cart-v1';
export const CART_MAX_QTY_PER_ITEM = 10;

export const HOME_REVALIDATE_SECONDS = 300;
export const HOME_CACHE_TAG = 'home';

export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? 'http://localhost:3000').replace(/\/$/, '');
export const IS_NOINDEX = process.env.NEXT_PUBLIC_NOINDEX === 'true';

// Browser chrome colours cannot read CSS variables, so these two mirror --bg in tokens.css.
export const THEME_COLOR = { light: '#f4f3ef', dark: '#0f1214' } as const;

