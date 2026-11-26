/**
 * What to do when the API fails. In the browser (and in development and tests) the built-in data
 * keeps the page usable. On the production server it must not: a page built or refreshed from
 * made-up or empty data would be shown to everybody. There the error is thrown instead, so the
 * build stops, or the last good page stays.
 */
export const mustNotFallBack = () => typeof window === "undefined" && process.env.NODE_ENV === "production";

export function orFallback<T>(label: string, error: unknown, fallback: () => T): T {
  if (mustNotFallBack()) throw new Error(`${label}: the API failed while rendering on the server`, { cause: error });
  console.warn(`${label}: the API failed, using the built-in data`, error);
  return fallback();
}
