/**
 * The private address of the staff panel, as the website's own server sees it (used by the
 * middleware only; nothing here reaches a browser).
 *
 * The address is not in this code or in the build: it is asked from the backend, which keeps it in
 * its database, and remembered for at most 30 seconds. It is forgotten at once when the owner
 * changes it through this server, and a request for a remembered address is checked with the
 * backend again, so an old address stops working immediately.
 *
 * Everybody who may not come in gets `NextResponse.next()`: no page and no file exists at the
 * private address, so Next answers exactly as it answers any unknown address.
 */
import { NextResponse, type NextRequest } from "next/server";
import { BOOT_SCRIPT } from "@/config/boot-script";

/** The folder the pages really live in. Nobody can ask for it. */
export const ADMIN_ROUTE = "/internal-admin";
/** Where a direct request for that folder is sent: there is nothing there. */
const NOWHERE = "/_missing";
export const VIEW_HEADER = "x-freya-admin-view";
export const PASS_HEADER = "x-freya-admin-pass";
export const BASE_HEADER = "x-freya-admin-base";
export const API_HEADER = "x-freya-admin-api";
const KEY_HEADER = "x-freya-gate-key";
const SEGMENT_HEADER = "x-freya-gate-segment";
const SESSION_COOKIE = "freya_staff";
/** Only for a development server; the backend refuses it anywhere else. */
const LOCAL_GATE_KEY = "freya-local-admin-gate-only";

export const REMEMBER_MS = 30_000;
const RETRY_MS = 5_000;
const WAIT_MS = 3_000;
const CHANGES_THE_ADDRESS = /^admin\/access\/change-path\/?$/;
/** The sign-in and invite endpoints: the only things that answer without a session. */
const DOOR = new Set([
  "POST auth/sign-in", "POST auth/code", "POST auth/enrol/start", "POST auth/enrol/confirm", "POST auth/sign-out",
  "GET invite/check", "POST invite/accept", "GET invite/page",
]);

export function gateKey(): string {
  return process.env.ADMIN_GATE_KEY || (process.env.NODE_ENV === "production" ? "" : LOCAL_GATE_KEY);
}

function backend(): string {
  const url = process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL || (process.env.NODE_ENV === "production" ? "" : "http://localhost:8010");
  return url.replace(/\/$/, "");
}

/** What the admin page checks before it draws anything: only the middleware can have put it there. */
export async function pagePass(key: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`admin-page:${key}`));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

type Names = { path: string; api: string };
let remembered: { names: Names | null; until: number } | null = null;

export function forgetAddress() {
  remembered = null;
}

async function ask(url: string, req: NextRequest | null, extra: Record<string, string> = {}): Promise<Record<string, unknown> | null> {
  // the visitor's headers go along, so the backend can read the proxy's address header it trusts
  const headers = req ? forwarded(req) : new Headers();
  headers.set(KEY_HEADER, gateKey());
  for (const [name, value] of Object.entries(extra)) headers.set(name, value);
  try {
    const res = await fetch(`${backend()}${url}`, { headers, cache: "no-store", signal: AbortSignal.timeout(WAIT_MS) });
    return res.ok ? ((await res.json()) as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

async function addresses(): Promise<Names | null> {
  if (!gateKey() || !backend()) return null;
  const now = Date.now();
  if (remembered && remembered.until > now) return remembered.names;
  const found = await ask("/internal/gate/config", null);
  const names = typeof found?.path === "string" && typeof found.api === "string" ? { path: found.path, api: found.api } : null;
  remembered = { names, until: now + (found ? REMEMBER_MS : RETRY_MS) };
  return names;
}

const NOT_FORWARDED = ["host", "connection", "content-length", "accept-encoding", "transfer-encoding", "expect", "upgrade", "keep-alive"];

/** The visitor's headers, without anything that speaks for this server. */
function forwarded(req: NextRequest): Headers {
  const headers = new Headers(req.headers);
  for (const name of NOT_FORWARDED) headers.delete(name);
  for (const name of [...headers.keys()]) if (name.startsWith("x-freya-")) headers.delete(name);
  return headers;
}

async function proxy(req: NextRequest, path: string): Promise<NextResponse> {
  const headers = forwarded(req);
  headers.set(KEY_HEADER, gateKey());
  const body = req.method === "GET" || req.method === "HEAD" ? undefined : await req.arrayBuffer();
  const res = await fetch(`${backend()}${path}`, { method: req.method, headers, body, redirect: "manual", cache: "no-store" });
  const out = new Headers(res.headers);
  for (const name of ["content-encoding", "content-length", "transfer-encoding", "connection", "keep-alive"]) out.delete(name);
  const empty = res.status === 204 || res.status === 304 || req.method === "HEAD";
  return new NextResponse(empty ? null : res.body, { status: res.status, headers: out });
}

let bootHash: Promise<string> | null = null;
/** The one inline script of the site (the theme, before the first paint), allowed by its exact text. */
function bootScriptHash(): Promise<string> {
  bootHash ??= crypto.subtle
    .digest("SHA-256", new TextEncoder().encode(BOOT_SCRIPT))
    .then((d) => `'sha256-${btoa(String.fromCharCode(...new Uint8Array(d)))}'`);
  return bootHash;
}

function originOf(value: string | undefined): string {
  try {
    return value ? new URL(value).origin : "";
  } catch {
    return "";
  }
}

export async function contentSecurityPolicy(nonce: string): Promise<string> {
  const dev = process.env.NODE_ENV !== "production";
  // what the staff screens load or send to besides this site: the shop's public API, the picture
  // server, the storage that takes uploads (ADMIN_CSP_UPLOAD_ORIGIN) and error reporting
  const api = originOf(process.env.NEXT_PUBLIC_API_URL || (dev ? "http://localhost:8010" : ""));
  const cdn = originOf(process.env.CDN_BASE_URL);
  const uploads = originOf(process.env.ADMIN_CSP_UPLOAD_ORIGIN);
  const sentry = originOf(process.env.NEXT_PUBLIC_SENTRY_DSN);
  const list = (...parts: string[]) => parts.filter(Boolean).join(" ");
  return [
    "default-src 'self'",
    // "eval" only for the development server's own tooling, never in a production build
    list("script-src 'self'", `'nonce-${nonce}'`, await bootScriptHash(), dev ? "'unsafe-eval'" : ""),
    "style-src 'self' 'unsafe-inline'",
    list("img-src 'self' data: blob:", api, cdn, uploads),
    "font-src 'self'",
    list("connect-src 'self'", api, cdn, uploads, sentry, dev ? "ws:" : ""),
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

export function pageHeaders(csp: string): Record<string, string> {
  return {
    "Content-Security-Policy": csp,
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "X-Robots-Tag": "noindex, nofollow",
  };
}

async function page(req: NextRequest, names: Names, rest: string, view: "signin" | "app"): Promise<NextResponse> {
  const nonce = btoa(crypto.randomUUID());
  const csp = await contentSecurityPolicy(nonce);
  const headers = forwarded(req);
  headers.set("host", req.headers.get("host") ?? "");
  headers.set(VIEW_HEADER, view);
  headers.set(PASS_HEADER, await pagePass(gateKey()));
  headers.set(BASE_HEADER, `/${names.path}`);
  headers.set(API_HEADER, `/${names.api}`);
  // Next reads the nonce from here and puts it on its own scripts
  headers.set("Content-Security-Policy", csp);
  const url = req.nextUrl.clone();
  url.pathname = `${ADMIN_ROUTE}${rest ? `/${rest}` : ""}`;
  const response = NextResponse.rewrite(url, { request: { headers } });
  for (const [name, value] of Object.entries(pageHeaders(csp))) response.headers.set(name, value);
  return response;
}

/**
 * What to do with a request that concerns the staff panel, or null when it is none of its business.
 * `NextResponse.next()` means "answer as for any unknown address".
 */
export async function frontDoor(req: NextRequest): Promise<NextResponse | null> {
  const { pathname, search } = req.nextUrl;
  if (pathname === ADMIN_ROUTE || pathname.startsWith(`${ADMIN_ROUTE}/`)) {
    const url = req.nextUrl.clone();
    url.pathname = `${NOWHERE}${pathname.slice(ADMIN_ROUTE.length)}`;
    return NextResponse.rewrite(url);
  }
  const [, first = "", ...others] = pathname.split("/");
  if (!first) return null;
  const names = await addresses();
  if (!names || (first !== names.path && first !== names.api)) return null;
  const rest = others.join("/");
  const signedCookie = req.cookies.has(SESSION_COOKIE);
  const door = first === names.path && rest.startsWith("gate/staff/") && DOOR.has(`${req.method} ${rest.slice("gate/staff/".length)}`);
  const root = first === names.path && rest === "" && (req.method === "GET" || req.method === "HEAD");
  // everything else needs a session: without even the cookie there is nothing to ask about
  if (!door && !root && !signedCookie) return NextResponse.next();

  const said = await ask("/internal/gate/check", req, { [SEGMENT_HEADER]: first });
  if (said?.current !== true) {
    forgetAddress(); // changed somewhere else, or not for this visitor
    return NextResponse.next();
  }
  const signedIn = said.signed_in === true;
  if (first === names.api) {
    if (!signedIn) return NextResponse.next();
    const response = await proxy(req, `${pathname}${search}`);
    if (response.ok && CHANGES_THE_ADDRESS.test(rest)) forgetAddress();
    return response;
  }
  if (door) return proxy(req, `${pathname}${search}`);
  if (rest.startsWith("gate/")) return NextResponse.next();
  if (root) return page(req, names, "", signedIn ? "app" : "signin");
  return signedIn ? page(req, names, rest, "app") : NextResponse.next();
}
