/**
 * How the website's own server calls the API (page builds and background refreshes).
 *  - it sends the shared server key, so these calls are not counted by the per visitor rate limits;
 *  - a call that fails for a passing reason (429, 502, 503, 504; in production also no connection)
 *    is tried again.
 * Never used in the browser.
 */
const LOCAL_KEY = "freya-local-page-builds-only"; // the backend accepts it in development only
const PASSING = new Set([429, 502, 503, 504]);
const TRIES = 5;

export function serverKey(apiUrl: string): string {
  const set = process.env.SERVER_RENDER_KEY;
  if (set) return set;
  return /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(apiUrl) ? LOCAL_KEY : "";
}

/** Seconds from Retry-After (at most 15), else a growing pause. */
export function pauseMs(attempt: number, retryAfter: string | null): number {
  const asked = Number(retryAfter);
  return asked > 0 ? Math.min(asked, 15) * 1000 : 500 * 2 ** attempt;
}

export function createServerFetch(apiUrl: string, wait: (ms: number) => Promise<void> = (ms) => new Promise((r) => setTimeout(r, ms))) {
  return async function serverFetch(request: Request): Promise<Response> {
    const key = serverKey(apiUrl);
    if (key) request.headers.set("X-Freya-Server-Key", key);
    // only reading is repeated
    const tries = request.method === "GET" ? TRIES : 1;
    for (let attempt = 0; ; attempt++) {
      const last = attempt >= tries - 1;
      try {
        const response = await fetch(request.clone());
        if (last || !PASSING.has(response.status)) return response;
        await wait(pauseMs(attempt, response.headers.get("retry-after")));
      } catch (error) {
        // while developing a backend that is switched off is normal: answer at once
        if (last || process.env.NODE_ENV !== "production") throw error;
        await wait(pauseMs(attempt, null));
      }
    }
  };
}
