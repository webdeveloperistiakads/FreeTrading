/**
 * Mock auth (Phase 1). Same shape the real backend will have in Phase 3: only the inside of this file changes.
 * Users live in localStorage "freya-users"; the session is the cookie "freya-session" (middleware reads it) plus localStorage.
 * The demo one-time code is always 123456.
 */
import { AuthError, authMessages, type AuthErrorCode, type User } from "./types";

export const DEMO_CODE = "123456";
const USERS = "freya-users";
const SESSION = "freya-session";
const OTP = "freya-otp";
const wait = (ms = 900) => new Promise((r) => setTimeout(r, ms));
const fail = (c: AuthErrorCode): never => { throw new AuthError(c, authMessages[c]); };

type Stored = User & { password?: string };
const readUsers = (): Stored[] => { try { return JSON.parse(localStorage.getItem(USERS) ?? "[]") as Stored[]; } catch { return []; } };
const writeUsers = (u: Stored[]) => localStorage.setItem(USERS, JSON.stringify(u));
const digits = (v: string) => v.replace(/\D/g, "");
const strip = (s: Stored): User => { const u = { ...s }; delete u.password; return u; };

interface OtpState { phone: string; purpose: string; expires: number; tries: number; lockedUntil?: number }
const readOtp = (): OtpState | null => { try { return JSON.parse(localStorage.getItem(OTP) ?? "null") as OtpState | null; } catch { return null; } };

function setSession(u: User, keep = true) {
  localStorage.setItem(SESSION, JSON.stringify(u));
  document.cookie = `${SESSION}=${u.id}; path=/; SameSite=Lax${keep ? `; max-age=${60 * 60 * 24 * 30}` : ""}`;
}

export function getSession(): User | null {
  try {
    const raw = localStorage.getItem(SESSION);
    const hasCookie = document.cookie.split("; ").some((c) => c.startsWith(`${SESSION}=`));
    if (!raw || !hasCookie) return null;
    return JSON.parse(raw) as User;
  } catch { return null; }
}

export async function login(identifier: string, password: string, keep = true): Promise<User> {
  await wait();
  const id = identifier.trim().toLowerCase();
  const user = readUsers().find((u) => u.phone === digits(id) || (u.email && u.email.toLowerCase() === id));
  if (!user) return fail("no_account");
  if (!user.password || user.password !== password) return fail("wrong_password");
  const clean = strip(user);
  setSession(clean, keep);
  return clean;
}

export async function requestOtp(phone: string, purpose: "login" | "signup" | "reset"): Promise<void> {
  await wait();
  const p = digits(phone);
  const exists = readUsers().some((u) => u.phone === p);
  if (purpose === "signup" && exists) return fail("phone_taken");
  if (purpose !== "signup" && !exists) return fail("no_account");
  const prev = readOtp();
  if (prev?.phone === p && prev.lockedUntil && prev.lockedUntil > Date.now()) return fail("too_many");
  localStorage.setItem(OTP, JSON.stringify({ phone: p, purpose, expires: Date.now() + 5 * 60_000, tries: 0 } satisfies OtpState));
}

/** Checks the code. For "login" it also starts the session. */
export async function verifyOtp(phone: string, code: string, keep = true): Promise<{ user?: User }> {
  await wait(700);
  const p = digits(phone);
  const o = readOtp();
  if (!o || o.phone !== p) return fail("code_expired");
  if (o.lockedUntil && o.lockedUntil > Date.now()) return fail("too_many");
  if (Date.now() > o.expires) return fail("code_expired");
  if (code !== DEMO_CODE) {
    const tries = o.tries + 1;
    localStorage.setItem(OTP, JSON.stringify({ ...o, tries, lockedUntil: tries >= 5 ? Date.now() + 10 * 60_000 : undefined }));
    return fail(tries >= 5 ? "too_many" : "wrong_code");
  }
  if (o.purpose === "login") {
    const user = readUsers().find((u) => u.phone === p);
    if (!user) return fail("no_account");
    const clean = strip(user);
    setSession(clean, keep);
    return { user: clean };
  }
  return {};
}

export async function signup(input: { name: string; phone: string; email?: string; password?: string; marketingSms?: boolean }): Promise<User> {
  await wait(500);
  const phone = digits(input.phone);
  const users = readUsers();
  if (users.some((u) => u.phone === phone)) return fail("phone_taken");
  const user: Stored = { id: `u_${Date.now().toString(36)}`, name: input.name.trim(), phone, email: input.email?.trim() || undefined, createdAt: new Date().toISOString(), marketingSms: Boolean(input.marketingSms), password: input.password };
  writeUsers([...users, user]);
  const clean = strip(user);
  setSession(clean);
  return clean;
}

export async function resetPassword(phone: string, password: string): Promise<User> {
  await wait(600);
  const p = digits(phone);
  const users = readUsers();
  const i = users.findIndex((u) => u.phone === p);
  if (i < 0) return fail("no_account");
  users[i] = { ...users[i]!, password };
  writeUsers(users);
  const clean = strip(users[i]!);
  setSession(clean);
  return clean;
}

export async function logout(): Promise<void> {
  localStorage.removeItem(SESSION);
  document.cookie = `${SESSION}=; path=/; max-age=0`;
}
