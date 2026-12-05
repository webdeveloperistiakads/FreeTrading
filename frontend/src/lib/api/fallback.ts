/**
 * What to do when the API fails. In the browser (and in development and tests) the caller's empty
 * value keeps the page usable. On the production server that must not happen: a page built or
 * refreshed from empty data would be shown to everybody. There the error is thrown instead, so the
 * build stops, or the last good page stays.
 */
export const mustNotFallBack = () => typeof window === "undefined" && process.env.NODE_ENV === "production";

export function orFallback<T>(label: string, error: unknown, fallback: () => T): T {
  if (mustNotFallBack()) throw new Error(`${label}: the API failed while rendering on the server`, { cause: error });
  console.warn(`${label}: the API failed, showing nothing`, error);
  return fallback();
}
