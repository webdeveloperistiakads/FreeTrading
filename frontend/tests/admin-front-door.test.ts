import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adminCall, adminLink, setAdminZone } from "@/config/admin";
import { ADMIN_ROUTE, forgetAddress, frontDoor, PASS_HEADER, REMEMBER_MS, VIEW_HEADER } from "@/lib/admin/front-door";
import { config, middleware } from "@/middleware";

const SITE = "http://site.test";
const OLD = "k3jd8sma0qpz7wye5ntb1vhc6xru9fg4";
const NEW = "z9qw4mxr7ayu2pls8kdo3fje6nhv1tgb";
const API = "m2c8vq5tzr9xwl4gk7yhd1ps6bnf3jea";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

/** A pretend backend: it holds the current address and who is signed in. */
const server = { path: OLD, allowed: true, asked: [] as { url: string; method: string; headers: Headers }[] };

beforeEach(() => {
  Object.assign(server, { path: OLD, allowed: true, asked: [] });
  forgetAddress();
  vi.stubEnv("ADMIN_GATE_KEY", "g".repeat(40));
  vi.stubEnv("API_INTERNAL_URL", "http://backend.test");
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const headers = new Headers(init.headers);
    const { pathname } = new URL(url);
    server.asked.push({ url: pathname, method: init.method ?? "GET", headers });
    if (pathname === "/internal/gate/config") return json({ path: server.path, api: API });
    if (pathname === "/internal/gate/check") {
      const current = server.allowed && [server.path, API].includes(headers.get("x-freya-gate-segment") ?? "");
      return json({ current, signed_in: current && (headers.get("cookie") ?? "").includes("freya_staff=good"), api: current ? API : null });
    }
    if (pathname.endsWith("/change-path")) server.path = NEW;
    return json({ from: "backend" });
  });
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

const request = (path: string, init: { method?: string; cookie?: string; headers?: Record<string, string> } = {}) =>
  new NextRequest(`${SITE}${path}`, { method: init.method ?? "GET", headers: { ...(init.cookie ? { cookie: init.cookie } : {}), ...init.headers } });

const answer = async (path: string, init?: Parameters<typeof request>[1]) => {
  const res = await middleware(request(path, init));
  return { status: res.status, headers: Object.fromEntries(res.headers) };
};
const SIGNED = "freya_staff=good";
const rewrittenTo = (res: Response) => new URL(res.headers.get("x-middleware-rewrite") ?? SITE).pathname;

describe("without a staff session", () => {
  it("answers a private address exactly like an unknown one", async () => {
    const missing = await answer("/nothing-here/at-all");
    for (const path of [`/${OLD}/orders`, `/${OLD}/gate`, `/${OLD}/gate/staff/nothing`, `/${OLD}/orders.csv`, `/${API}`, `/${API}/admin/me`, `/${API}/admin/reports/orders.csv`]) {
      for (const method of ["GET", "POST", "DELETE"]) {
        for (const cookie of [undefined, "freya_staff=made-up", "freya_access=a-customer"]) {
          expect(await answer(path, { method, cookie }), `${method} ${path} ${cookie}`).toEqual(missing);
        }
      }
    }
    expect(await answer(`/${OLD}`, { method: "POST" })).toEqual(missing);
  });

  it("treats the old guessable addresses as nothing special", async () => {
    const missing = await answer("/nothing-here");
    for (const path of ["/admin", "/staff-desk", "/staff-desk/login", "/login-admin", "/wp-admin"]) expect(await answer(path)).toEqual(missing);
    expect(server.asked.filter((c) => c.url !== "/internal/gate/config")).toEqual([]);
  });

  it("never serves the folder the pages live in", async () => {
    for (const path of [ADMIN_ROUTE, `${ADMIN_ROUTE}/orders`]) {
      const res = await middleware(request(path, { cookie: SIGNED, headers: { [VIEW_HEADER]: "app", [PASS_HEADER]: "forged" } }));
      expect(rewrittenTo(res)).toBe(path.replace(ADMIN_ROUTE, "/_missing"));
    }
  });

  it("shows the sign in page at the private address, with strict headers", async () => {
    const res = await middleware(request(`/${OLD}`, { headers: { [VIEW_HEADER]: "app" } }));
    expect(rewrittenTo(res)).toBe(ADMIN_ROUTE);
    expect(res.headers.get(`x-middleware-request-${VIEW_HEADER}`)).toBe("signin");
    const csp = res.headers.get("content-security-policy") ?? "";
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).toMatch(/script-src 'self' 'nonce-[^']+' 'sha256-[^']+'/);
    expect(csp.split(";").find((p) => p.trim().startsWith("script-src"))).not.toContain("'unsafe-inline'");
    expect(res.headers.get("cache-control")).toBe("no-store");
    expect(res.headers.get("referrer-policy")).toBe("no-referrer");
    expect(res.headers.get("x-content-type-options")).toBe("nosniff");
    expect(res.headers.get("permissions-policy")).toBe("camera=(), microphone=(), geolocation=()");
    expect(res.headers.get("cross-origin-opener-policy")).toBe("same-origin");
    expect(res.headers.get("x-robots-tag")).toBe("noindex, nofollow");
  });

  it("has no eval in a production build", async () => {
    vi.stubEnv("NODE_ENV", "production");
    const res = await middleware(request(`/${OLD}`));
    expect(res.headers.get("content-security-policy")).not.toContain("unsafe-eval");
  });

  it("passes the sign in and invite endpoints on, with the gate key and not the visitor's", async () => {
    const res = await middleware(request(`/${OLD}/gate/staff/auth/sign-in`, { method: "POST", headers: { "x-freya-gate-key": "forged" } }));
    expect(await res.json()).toEqual({ from: "backend" });
    const sent = server.asked.at(-1);
    expect(sent?.url).toBe(`/${OLD}/gate/staff/auth/sign-in`);
    expect(sent?.headers.get("x-freya-gate-key")).toBe("g".repeat(40));
  });

  it("gives nothing at all to an address the allow-list shuts out", async () => {
    server.allowed = false;
    const missing = await answer("/nothing-here");
    for (const path of [`/${OLD}`, `/${OLD}/orders`, `/${API}/admin/me`]) expect(await answer(path, { cookie: SIGNED })).toEqual(missing);
    expect(await answer(`/${OLD}/gate/staff/auth/sign-in`, { method: "POST" })).toEqual(missing);
  });

  it("stays shut when the website has no gate key", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("ADMIN_GATE_KEY", "");
    expect(await frontDoor(request(`/${OLD}`))).toBeNull();
    expect(server.asked).toEqual([]);
  });
});

describe("with a staff session", () => {
  it("shows the panel and passes its calls on", async () => {
    const res = await middleware(request(`/${OLD}/orders`, { cookie: SIGNED }));
    expect(rewrittenTo(res)).toBe(`${ADMIN_ROUTE}/orders`);
    expect(res.headers.get(`x-middleware-request-${VIEW_HEADER}`)).toBe("app");
    const call = await middleware(request(`/${API}/admin/reports/orders.csv`, { cookie: SIGNED }));
    expect(await call.json()).toEqual({ from: "backend" });
  });

  it("follows a changed address at once after a change through this server", async () => {
    expect(rewrittenTo(await middleware(request(`/${OLD}`)))).toBe(ADMIN_ROUTE);
    await middleware(request(`/${API}/admin/access/change-path`, { method: "POST", cookie: SIGNED }));
    const missing = await answer("/nothing-here");
    expect(await answer(`/${OLD}`)).toEqual(missing);
    expect(await answer(`/${OLD}/orders`, { cookie: SIGNED })).toEqual(missing);
    expect(rewrittenTo(await middleware(request(`/${NEW}`)))).toBe(ADMIN_ROUTE);
  });

  it("drops an old address at once, and learns a new one within 30 seconds, after a change made elsewhere", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    await middleware(request(`/${OLD}`));
    server.path = NEW; // the console command, or another web server
    const gone = await middleware(request(`/${OLD}`));
    expect(gone.headers.get("x-middleware-next")).toBe("1");
    expect(rewrittenTo(await middleware(request(`/${NEW}`)))).toBe(ADMIN_ROUTE);

    server.path = OLD; // and one nobody asked about the old address for
    expect((await middleware(request(`/${OLD}`))).headers.get("x-middleware-next")).toBe("1");
    vi.setSystemTime(Date.now() + REMEMBER_MS + 1);
    expect(rewrittenTo(await middleware(request(`/${OLD}`)))).toBe(ADMIN_ROUTE);
  });
});

describe("what the browser holds", () => {
  it("sends staff calls to the private addresses, and only on a staff page", () => {
    setAdminZone({ base: `/${OLD}`, api: `/${API}` });
    vi.stubGlobal("window", {});
    vi.stubGlobal("location", { origin: SITE, pathname: `/${OLD}/orders` });
    expect(adminCall("http://api.test/api/v1/staff/auth/sign-in")).toBe(`${SITE}/${OLD}/gate/staff/auth/sign-in`);
    expect(adminCall("http://api.test/api/v1/admin/orders?q=1")).toBe(`${SITE}/${API}/admin/orders?q=1`);
    expect(adminCall("http://api.test/api/v1/uploads/confirm")).toBe(`${SITE}/${API}/uploads/confirm`);
    expect(adminCall("http://api.test/api/v1/products")).toBeNull();
    expect(adminLink("orders")).toBe(`/${OLD}/orders`);
    vi.stubGlobal("location", { origin: SITE, pathname: "/cart" });
    expect(adminCall("http://api.test/api/v1/admin/orders")).toBeNull();
    setAdminZone({ base: "", api: "" });
  });

  it("has no private address written in the website's code", () => {
    const files: string[] = [];
    const walk = (dir: string) => {
      for (const name of readdirSync(dir)) {
        const path = join(dir, name);
        if (statSync(path).isDirectory()) walk(path);
        else if (/\.(ts|tsx|js|json|txt|xml)$/.test(name) && name !== "schema.d.ts") files.push(path);
      }
    };
    walk("src");
    walk("public");
    const wrong = files.filter((f) => /NEXT_PUBLIC_ADMIN_PATH|staff-desk/.test(readFileSync(f, "utf8")));
    expect(wrong).toEqual([]);
  });

  it("covers addresses that look like files", () => {
    const matcher = new RegExp(`^${config.matcher[0]}$`);
    for (const path of [`/${API}/admin/reports/orders.csv`, "/api/v1/admin/me", "/robots.txt"]) expect(matcher.test(path), path).toBe(true);
    expect(matcher.test("/_next/static/chunk.js")).toBe(false);
  });
});
