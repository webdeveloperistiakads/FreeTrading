import { LOCALES, DEFAULT_LOCALE, LOCALE_COOKIE, COOKIE_MAX_AGE_SECONDS } from '@/lib/constants';
import type { Locale } from '@/types/api';

export const routing = {
  locales: LOCALES as Locale[],
  defaultLocale: DEFAULT_LOCALE,
  localePrefix: 'as-needed' as const,
  localeCookie: { name: LOCALE_COOKIE, maxAge: COOKIE_MAX_AGE_SECONDS },
  localeDetection: false,
  // lib/seo.ts already prints hreflang tags; the middleware header would duplicate them.
  alternateLinks: false,
};

export function isLocale(value: string | undefined): value is Locale {
  return LOCALES.includes(value as Locale);
}

