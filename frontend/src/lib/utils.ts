import type { Locale } from '@/types/api';
import { DEFAULT_LOCALE } from '@/lib/constants';

export function cn(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(' ');
}

/** Slugs are shared by both locales, so a Bangla URL is the English path with a /bn prefix (lang.md §2). */
export function localePath(locale: Locale, path: string): string {
  if (locale === DEFAULT_LOCALE) return path;
  return path === '/' ? `/${locale}` : `/${locale}${path}`;
}

