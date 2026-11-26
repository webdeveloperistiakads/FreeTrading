import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const apiError = (code: string, message: string, status: number, details: unknown = {}) => json({ error: { code, message, details, request_id: "r1" } }, status);

const ME = { id: "u1", name: "Rafiq Hasan", phone: "+8801712345678", email: "rafiq@example.com", phone_verified: true, marketing_sms: true, theme_pref: "dark", roles: ["customer"], has_password: true, created_at: "2026-11-25T00:00:00Z" };

interface Call { method: string; path: string; body: unknown; csrf: string | null; credentials: string }

/** Install a fake fetch and a fake browser. `handler` answers each call. */
async function setup(handler: (call: Call) => Response | Promise<Response>, cookie = "freya_csrf=tok123") {
  vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api.test");
  vi.stubGlobal("window", {});
  vi.stubGlobal("document", { cookie });
  const calls: Call[] = [];
  vi.stubGlobal("fetch", async (raw: RequestInfo | URL, init?: RequestInit) => {
    const input = raw instanceof Request ? raw : new Request(raw, init);
    const url = new URL(input.url);
    const text = await input.clone().text();
    const call: Call = { method: input.method, path: url.pathname, body: text ? JSON.parse(text) : undefined, csrf: input.headers.get("x-csrf-token"), credentials: input.credentials };
    calls.push(call);
    return handler(call);
  });
  vi.resetModules();
  const auth = await import("@/lib/auth/api");
  const { AuthError } = await import("@/lib/auth/types");
  return { auth, AuthError, calls };
}

describe("real auth client", () => {
  beforeEach(() => vi.resetModules());
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("logs in with the cookie jar, sends the csrf header and maps the user", async () => {
    const { auth, calls } = await setup(() => json({ user: ME }));
    const user = await auth.login(" 01712345678 ", "secret-pass-1", false);
    expect(user).toEqual({ id: "u1", name: "Rafiq Hasan", phone: "01712345678", email: "rafiq@example.com", createdAt: "2026-11-25T00:00:00Z", marketingSms: true, roles: ["customer"] });
    expect(calls[0]).toMatchObject({ method: "POST", path: "/api/v1/auth/login", csrf: "tok123", credentials: "include" });
    expect(calls[0]?.body).toEqual({ identifier: "01712345678", password: "secret-pass-1", remember_me: false });
  });

  it("turns the backend errors into the messages the screens already know", async () => {
    const cases: [Response, string, string?][] = [
      [apiError("no_account", "We could not find an account.", 404), "no_account"],
      [apiError("wrong_password", "Wrong password. Try again or log in with a code.", 401), "wrong_password", "Wrong password. Try again or log in with a code."],
      [apiError("rate_limited", "Too many requests. Try again in 57 seconds.", 429), "too_many", "Too many requests. Try again in 57 seconds."],
      [apiError("too_many_tries", "Too many tries. Please wait 10 minutes.", 429), "too_many", "Too many tries. Please wait 10 minutes."],
      [apiError("wrong_code", "That code is not right. You have 4 tries left.", 400, { attempts_left: 4 }), "wrong_code", "That code is not right. You have 4 tries left."],
      [apiError("code_expired", "This code has expired.", 400), "code_expired"],
      [apiError("phone_taken", "This phone number already has an account.", 409), "phone_taken"],
      [apiError("account_blocked", "Blocked.", 403), "blocked"],
      [apiError("something_new", "Odd.", 500), "invalid"],
    ];
    for (const [response, code, message] of cases) {
      const { auth, AuthError } = await setup(() => response.clone());
      const error = await auth.login("01712345678", "x").catch((e) => e);
      expect(error).toBeInstanceOf(AuthError);
      expect(error.code).toBe(code);
      if (message) expect(error.message).toBe(message);
    }
  });

  it("says so when the network is down", async () => {
    const { auth } = await setup(() => {
      throw new TypeError("Failed to fetch");
    });
    await expect(auth.login("01712345678", "x")).rejects.toMatchObject({ code: "network" });
  });

  it("getSession: a guest makes no call, a logged in person comes from GET /me", async () => {
    const guest = await setup(() => json({}), "");
    expect(await guest.auth.getSession()).toBeNull();
    expect(guest.calls).toHaveLength(0);

    const logged = await setup(() => json(ME));
    expect((await logged.auth.getSession())?.phone).toBe("01712345678");
    expect(logged.calls[0]).toMatchObject({ method: "GET", path: "/api/v1/me" });

    const stale = await setup(() => apiError("session_expired", "Your session has ended.", 401));
    expect(await stale.auth.getSession()).toBeNull();
  });

  it("a Google account without a phone has an empty phone", async () => {
    const { auth } = await setup(() => json({ ...ME, phone: null, email: null }));
    const user = await auth.getSession();
    expect(user).toMatchObject({ phone: "", email: undefined });
  });

  it("sign up: code check gives a token that signup() sends", async () => {
    const { auth, AuthError, calls } = await setup((call) => {
      if (call.path.endsWith("/otp/request")) return json({ ok: true, expires_in_seconds: 300, resend_after_seconds: 60 });
      if (call.path.endsWith("/otp/verify")) return json({ verified: true, signup_token: "signup-token-123", user: null });
      return json({ user: ME }, 201);
    });
    await expect(auth.signup({ name: "Rafiq Hasan", phone: "01712345678" })).rejects.toBeInstanceOf(AuthError); // no code check yet

    await auth.requestOtp("01712345678", "signup");
    expect(calls[0]?.body).toEqual({ phone: "01712345678", purpose: "signup" });
    expect(await auth.verifyOtp("01712345678", "123456")).toEqual({});
    expect(calls[1]?.body).toEqual({ phone: "01712345678", code: "123456", purpose: "signup", remember_me: true });

    const user = await auth.signup({ name: " Rafiq Hasan ", phone: "01712345678", email: "", password: "", marketingSms: true });
    expect(user.id).toBe("u1");
    expect(calls[2]?.body).toEqual({ name: "Rafiq Hasan", phone: "01712345678", marketing_sms: true, accepted_terms: true, signup_token: "signup-token-123", remember_me: true });
    // The token is single use.
    await expect(auth.signup({ name: "Rafiq Hasan", phone: "01712345678" })).rejects.toMatchObject({ code: "code_expired" });
  });

  it("log in with a code returns the user", async () => {
    const { auth, calls } = await setup((call) => (call.path.endsWith("/otp/verify") ? json({ verified: true, signup_token: null, user: ME }) : json({ ok: true })));
    await auth.requestOtp("01712345678", "login");
    const res = await auth.verifyOtp("01712345678", "123456", true);
    expect(res.user?.name).toBe("Rafiq Hasan");
    expect(calls[1]?.body).toMatchObject({ purpose: "login" });
  });

  it("reset password: check the code first, use it when the password is saved", async () => {
    const { auth, calls } = await setup((call) => {
      if (call.path.endsWith("/password/reset")) return json({ user: ME });
      if (call.path.endsWith("/otp/verify")) return json({ verified: true, signup_token: null, user: null });
      return json({ ok: true, expires_in_seconds: 300, resend_after_seconds: 60 });
    });
    await expect(auth.resetPassword("01712345678", "new-password-1")).rejects.toMatchObject({ code: "code_expired" });
    await auth.requestOtp("01712345678", "reset");
    expect(calls[0]?.path).toBe("/api/v1/auth/password/forgot");
    expect(await auth.verifyOtp("01712345678", "654321")).toEqual({});
    expect(calls[1]?.body).toMatchObject({ purpose: "reset_password" });
    const user = await auth.resetPassword("01712345678", "new-password-1");
    expect(user.phone).toBe("01712345678");
    expect(calls[2]?.body).toEqual({ phone: "01712345678", code: "654321", new_password: "new-password-1" });
  });

  it("logout calls the backend and never throws", async () => {
    const ok = await setup(() => json({ ok: true }));
    await ok.auth.logout();
    expect(ok.calls[0]).toMatchObject({ method: "POST", path: "/api/v1/auth/logout", csrf: "tok123" });
    const down = await setup(() => {
      throw new TypeError("offline");
    });
    await expect(down.auth.logout()).resolves.toBeUndefined();
  });

  it("refreshes the login once when the 15 minute cookie ran out, then repeats the call", async () => {
    let me = 0;
    const { auth, calls } = await setup((call) => {
      if (call.path === "/api/v1/auth/refresh") return json({ user: ME });
      me += 1;
      return me === 1 ? apiError("token_expired", "Your session needs a refresh.", 401) : json(ME);
    });
    const user = await auth.getSession();
    expect(user?.name).toBe("Rafiq Hasan");
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual(["GET /api/v1/me", "POST /api/v1/auth/refresh", "GET /api/v1/me"]);
    expect(calls[1]?.csrf).toBe("tok123");
  });

  it("does not loop when the refresh fails", async () => {
    const { auth, calls } = await setup((call) => (call.path.endsWith("/refresh") ? apiError("session_expired", "Ended", 401) : apiError("token_expired", "x", 401)));
    expect(await auth.getSession()).toBeNull();
    expect(calls.filter((c) => c.path.endsWith("/refresh"))).toHaveLength(1);
  });

  it("many calls that need a refresh share one refresh", async () => {
    let refreshed = false;
    const { auth, calls } = await setup((call) => {
      if (call.path.endsWith("/refresh")) {
        refreshed = true;
        return json({ user: ME });
      }
      return refreshed ? json(ME) : apiError("token_expired", "x", 401);
    });
    await Promise.all([auth.getSession(), auth.getSession(), auth.getSession()]);
    expect(calls.filter((c) => c.path.endsWith("/refresh"))).toHaveLength(1);
  });
});
