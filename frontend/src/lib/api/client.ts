/**
 * Typed HTTP client for the Freya backend (FastAPI). Types come from the backend's OpenAPI schema:
 * run `npm run api:types` with the backend running on http://localhost:8010 to refresh schema.d.ts.
 * Cookies are sent with every call (credentials: "include"); tokens never touch localStorage.
 *
 * Three jobs besides making calls:
 *  - on a staff page, sends the staff calls through this website to their private addresses;
 *  - copies the freya_csrf cookie into the X-CSRF-Token header on every call that changes data;
 *  - when the 15 minute login ran out, refreshes it once (all calls wait for the same refresh) and
 *    repeats the call, so the shopper never notices. The server says "token_expired", or, when the
 *    browser already dropped the cookie, "not_logged_in" / "login_required" while the CSRF cookie
 *    (which lives as long as the session) is still there.
 */
import createClient, { type Middleware } from "openapi-fetch";
import { adminCall } from "@/config/admin";
import type { paths } from "./schema";
import { createServerFetch } from "./server-fetch";

/**
 * Base URL of the backend. ON by default: while developing it is http://localhost:8010, so the real
 * API is used as soon as the backend runs.
 * In production set NEXT_PUBLIC_API_URL. Setting it to an empty string turns the API off (the built-in
 * demo data only).
 */
const DEFAULT_API_URL = process.env.NODE_ENV === "production" ? "" : "http://localhost:8010";
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? DEFAULT_API_URL).replace(/\/$/, "");
export const apiEnabled = API_URL !== "";

export const CSRF_COOKIE = "freya_csrf";
/** Staff have their own, so a customer login ending in this browser leaves the staff session whole. */
export const STAFF_CSRF_COOKIE = "freya_staff_csrf";
const STAFF_PATH = /^\/api\/v1\/(admin|pharmacy|staff)(\/|$)/;
/** The staff session cookie also goes to uploads. */
const STAFF_CSRF_PATH = /^\/api\/v1\/(admin|pharmacy|staff|uploads)(\/|$)/;

/** The value to send back in X-CSRF-Token with a call to this address. */
function csrfToken(url: string): string | null {
  const staff = STAFF_CSRF_PATH.test(new URL(url).pathname) ? readCookie(STAFF_CSRF_COOKIE) : null;
  return staff ?? readCookie(CSRF_COOKIE);
}

/** Shown by the staff panel when the server asks for a fresh two-factor code before a dangerous
 * action. True: proven, repeat the call. */
let askStepUp: (() => Promise<boolean>) | null = null;
export function onStepUpRequired(ask: (() => Promise<boolean>) | null) {
  askStepUp = ask;
}

/** The CSRF cookie is readable on purpose. Its presence also tells us "someone may be logged in". */
export function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const hit = document.cookie.split("; ").find((c) => c.startsWith(`${name}=`));
  return hit ? decodeURIComponent(hit.slice(name.length + 1)) : null;
}

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
let refreshing: Promise<boolean> | null = null;

/** Swap the refresh cookie for new cookies. True when the session continues. */
export function refreshSession(): Promise<boolean> {
  refreshing ??= fetch(`${API_URL}/api/v1/auth/refresh`, {
    method: "POST",
    credentials: "include",
    headers: { "X-CSRF-Token": readCookie(CSRF_COOKIE) ?? "" },
  })
    // 409 = another tab refreshed a moment ago: its new cookies are already in place.
    .then((r) => r.ok || r.status === 409)
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

/** What was sent, kept in case it has to be sent again, and the address it was written as. */
const copies = new Map<string, { copy: Request; url: string }>();

/** The same call to another address. */
async function readdressed(request: Request, url: string): Promise<Request> {
  const body = SAFE_METHODS.has(request.method) ? undefined : await request.arrayBuffer();
  return new Request(url, { method: request.method, headers: request.headers, body, credentials: "include", signal: request.signal });
}

const sessionMiddleware: Middleware = {
  async onRequest({ request, id }) {
    const url = request.url;
    if (!SAFE_METHODS.has(request.method)) {
      const token = csrfToken(url);
      if (token) request.headers.set("X-CSRF-Token", token);
    }
    const hidden = adminCall(url);
    const sent = hidden ? await readdressed(request, hidden) : request;
    copies.set(id, { copy: sent.clone(), url });
    return sent;
  },
  async onResponse({ response, id }) {
    const kept = copies.get(id);
    copies.delete(id);
    if (!kept) return undefined;
    const { copy, url } = kept;
    const path = new URL(url).pathname;
    if ( (response.status !== 401 && response.status !== 403) || path.includes("/auth/")) return undefined;
    const body = (await response.clone().json().catch(() => null)) as { error?: { code?: string } } | null;
    const code = body?.error?.code;
    if (code === "step_up_required" && askStepUp) {
      if (!(await askStepUp())) return undefined;
      const fresh = csrfToken(url);
      if (fresh && !SAFE_METHODS.has(copy.method)) copy.headers.set("X-CSRF-Token", fresh);
      return fetch(copy);
    }
    // a staff session is not renewed: it ends, and they sign in again
    if (response.status !== 401 || STAFF_PATH.test(path)) return undefined;
    const dropped = (code === "not_logged_in" || code === "login_required") && Boolean(readCookie(CSRF_COOKIE));
    if ((code !== "token_expired" && !dropped) || !(await refreshSession())) return undefined;
    const token = readCookie(CSRF_COOKIE);
    if (token && !SAFE_METHODS.has(copy.method)) copy.headers.set("X-CSRF-Token", token);
    return fetch(copy);
  },
  onError({ id }) {
    copies.delete(id);
  },
};

const onServer = typeof window === "undefined";
export const api = createClient<paths>({ baseUrl: API_URL, credentials: "include", ...(onServer ? { fetch: createServerFetch(API_URL) } : {}) });
if (typeof window !== "undefined") api.use(sessionMiddleware);

/** The backend's one error shape: { error: { code, message, details, request_id } }. */
export class ApiError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    public readonly status: number,
    public readonly requestId?: string | null,
    public readonly details: Record<string, unknown> = {},
  ) {
    super(message);
  }
}

export function toApiError(error: unknown, status: number): ApiError {
  const e = (error as { error?: { code?: string; message?: string; request_id?: string | null; details?: Record<string, unknown> } } | undefined)?.error;
  return new ApiError(e?.code ?? "unknown_error", e?.message ?? "Something went wrong.", status, e?.request_id, e?.details);
}
