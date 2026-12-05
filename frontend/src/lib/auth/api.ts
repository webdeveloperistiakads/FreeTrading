/**
 * Real auth: talks to the Freya backend (/api/v1/auth and /api/v1/me). Replaces the old mock; the
 * function names and what they return are the same, so the log in pop-up and pages did not change.
 *
 * Login lives in cookies set by the backend (freya_access, freya_refresh, both httpOnly, and freya_csrf).
 * Nothing secret is kept in JavaScript or localStorage.
 */
import { api, readCookie, CSRF_COOKIE, type ApiError, toApiError } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { AuthError, authMessages, type AuthErrorCode, type User } from "./types";

type Me = components["schemas"]["MeOut"];
type Purpose = "login" | "signup" | "reset";

/** Other tabs listen for this key to learn about a login or logout. */
export const AUTH_PING_KEY = "freya-auth-ping";
const ping = () => {
  try { localStorage.setItem(AUTH_PING_KEY, String(Date.now())); } catch { /* private mode */ }
};

const digits = (v: string) => v.replace(/\D/g, "");
/** +8801712345678 -> 01712345678 */
const localPhone = (p: string | null | undefined) => (p ?? "").replace(/^\+?88/, "");

const CODES: Record<string, AuthErrorCode> = {
  phone_taken: "phone_taken",
  email_taken: "email_taken",
  wrong_password: "wrong_password",
  no_password: "no_password",
  no_account: "no_account",
  wrong_code: "wrong_code",
  code_expired: "code_expired",
  too_many_tries: "too_many",
  rate_limited: "too_many",
  account_blocked: "blocked",
  invalid_signup_token: "code_expired",
};

function toAuthError(error: ApiError): AuthError {
  const code = CODES[error.code] ?? "invalid";
  // The server's text is already plain and exact ("... You have 4 tries left.", "Try again in 40 seconds.").
  const useServerText = code === "wrong_code" || error.code === "rate_limited" || code === "too_many";
  return new AuthError(code, useServerText ? error.message : authMessages[code]);
}

/** Run a call, turn the backend's error shape (or a network failure) into an AuthError. */
async function call<T>(run: () => Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  let res;
  try {
    res = await run();
  } catch {
    throw new AuthError("network", authMessages.network);
  }
  if (res.error !== undefined || res.data === undefined) throw toAuthError(toApiError(res.error, res.response.status));
  return res.data;
}

export function toUser(me: Me): User {
  return { id: me.id, name: me.name, phone: localPhone(me.phone), email: me.email ?? undefined, createdAt: me.created_at, marketingSms: me.marketing_sms, roles: me.roles };
}

/** Pieces that must survive between two steps of one flow (kept in memory only, gone on reload). */
const purposes = new Map<string, Purpose>();
const signupTokens = new Map<string, string>();
const resetCodes = new Map<string, string>();

/** Who is logged in (GET /me), or null for a guest. Never throws. */
export async function getSession(): Promise<User | null> {
  // No csrf cookie means no login cookies at all: skip the call for plain guests.
  if (!readCookie(CSRF_COOKIE)) return null;
  try {
    const res = await api.GET("/api/v1/me");
    return res.data ? toUser(res.data) : null;
  } catch {
    return null;
  }
}

export async function login(identifier: string, password: string, keep = true): Promise<User> {
  const id = identifier.trim();
  const data = await call(() => api.POST("/api/v1/auth/login", { body: { identifier: id, password, remember_me: keep } }));
  ping();
  return toUser(data.user);
}

export async function requestOtp(phone: string, purpose: Purpose): Promise<void> {
  const p = digits(phone);
  purposes.set(p, purpose);
  if (purpose === "reset") await call(() => api.POST("/api/v1/auth/password/forgot", { body: { phone: p } }));
  else await call(() => api.POST("/api/v1/auth/otp/request", { body: { phone: p, purpose } }));
}

/**
 * Checks the code. "login": also logs in. "signup": keeps the signup token for signup(). "reset": the code
 * is checked now and used by resetPassword() when the new password is saved.
 */
export async function verifyOtp(phone: string, code: string, keep = true, purpose?: Purpose): Promise<{ user?: User }> {
  const p = digits(phone);
  const kind = purpose ?? purposes.get(p) ?? "login";
  const data = await call(() =>
    api.POST("/api/v1/auth/otp/verify", { body: { phone: p, code, purpose: kind === "reset" ? "reset_password" : kind, remember_me: keep } }),
  );
  if (kind === "signup" && data.signup_token) signupTokens.set(p, data.signup_token);
  if (kind === "reset") resetCodes.set(p, code);
  if (data.user) {
    ping();
    return { user: toUser(data.user) };
  }
  return {};
}

export async function signup(input: { name: string; phone: string; email?: string; password?: string; marketingSms?: boolean }): Promise<User> {
  const p = digits(input.phone);
  const token = signupTokens.get(p);
  if (!token) throw new AuthError("code_expired", authMessages.code_expired);
  const data = await call(() =>
    api.POST("/api/v1/auth/signup", {
      body: {
        name: input.name.trim(),
        phone: p,
        email: input.email?.trim() || undefined,
        password: input.password || undefined,
        marketing_sms: Boolean(input.marketingSms),
        accepted_terms: true,
        signup_token: token,
        remember_me: true,
      },
    }),
  );
  signupTokens.delete(p);
  ping();
  return toUser(data.user);
}

export async function resetPassword(phone: string, password: string): Promise<User> {
  const p = digits(phone);
  const code = resetCodes.get(p);
  if (!code) throw new AuthError("code_expired", authMessages.code_expired);
  const data = await call(() => api.POST("/api/v1/auth/password/reset", { body: { phone: p, code, new_password: password } }));
  resetCodes.delete(p);
  ping();
  return toUser(data.user);
}

export async function logout(): Promise<void> {
  try {
    await api.POST("/api/v1/auth/logout");
  } catch {
    /* offline: the cookies end on their own */
  }
  ping();
}
