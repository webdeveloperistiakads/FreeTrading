import type { Locale } from '@/types/api';

const NUMBER_LOCALE: Record<Locale, string> = { en: 'en-IN', bn: 'bn-BD' };
const POISHA_PER_TAKA = 100;

const formatters = new Map<Locale, Intl.NumberFormat>();

function formatter(locale: Locale): Intl.NumberFormat {
  let existing = formatters.get(locale);
  if (!existing) {
    existing = new Intl.NumberFormat(NUMBER_LOCALE[locale], { maximumFractionDigits: 0 });
    formatters.set(locale, existing);
  }
  return existing;
}

/** Whole-number display with South Asian grouping and the locale's digits. */
export function number(value: number, locale: Locale): string {
  return formatter(locale).format(value);
}

/** Money arrives in poisha and shows as whole taka: 119000 becomes ৳1,190 or ৳১,১৯০. */
export function money(poisha: number, locale: Locale): string {
  return `৳${number(Math.round(poisha / POISHA_PER_TAKA), locale)}`;
}

export function percent(value: number, locale: Locale): string {
  return `-${number(value, locale)}%`;
}

export function rating(value: number, locale: Locale): string {
  return new Intl.NumberFormat(NUMBER_LOCALE[locale], {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  }).format(value);
}

/** Two-digit clock segment in the locale's digits. */
export function clockDigits(value: number, locale: Locale): string {
  return new Intl.NumberFormat(NUMBER_LOCALE[locale], {
    minimumIntegerDigits: 2,
    useGrouping: false,
  }).format(value);
}

const BENGALI_ZERO = 0x09e6;

export function toAsciiDigits(value: string): string {
  return value.replace(/[০-৯]/g, (digit) => String(digit.charCodeAt(0) - BENGALI_ZERO));
}

