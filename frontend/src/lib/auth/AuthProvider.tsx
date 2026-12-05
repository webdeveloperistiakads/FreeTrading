"use client";

import { useCallback, useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useToast } from "@/components/ui/overlays";
import { useWishlist } from "@/lib/stores";
import * as api from "./api";
import { requireAuth, type GateAction } from "./gate";
import { runPending, type PendingResult } from "./pendingAction";
import { useAuthStore } from "./store";

/** Pages that need an account (the same list as middleware.ts). */
const PROTECTED = /^\/(checkout|cart|account|orders|invoices|wishlist)(\/|$)/;

/**
 * Asks the backend who is logged in (GET /me) once on load, keeps tabs in sync, and sends a guest who
 * is on a page that needs an account to /login. Mount once in the root layout.
 */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const setUser = useAuthStore((s) => s.setUser);
  const status = useAuthStore((s) => s.status);
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    let alive = true;
    const load = () => { void api.getSession().then((u) => { if (alive) setUser(u); }); };
    load();
    const onStorage = (e: StorageEvent) => { if (e.key === api.AUTH_PING_KEY) load(); };
    addEventListener("storage", onStorage);
    return () => { alive = false; removeEventListener("storage", onStorage); };
  }, [setUser]);

  // The hearts belong to the account: load them on login, clear them on logout.
  const userId = useAuthStore((s) => s.user?.id);
  useEffect(() => {
    if (status === "authed") void useWishlist.getState().load();
    else if (status === "guest") useWishlist.getState().reset();
  }, [status, userId]);

  // The login cookie may be gone even though the page was let in (a stale cookie): send them to log in.
  useEffect(() => {
    if (status === "guest" && PROTECTED.test(pathname)) {
      router.replace(`/login?next=${encodeURIComponent(pathname + location.search)}`);
    }
  }, [status, pathname, router]);

  return <>{children}</>;
}

/** Where to go after logging in: ?next= first, then what the saved action wants, then the page they came from. */
export function destinationAfterLogin(result: PendingResult | null): string | null {
  const next = new URLSearchParams(location.search).get("next");
  if (next && next.startsWith("/") && !next.startsWith("//")) return next;
  return result?.redirect ?? result?.action.returnTo ?? null;
}

export function useAuth() {
  const user = useAuthStore((s) => s.user);
  const status = useAuthStore((s) => s.status);
  const setUser = useAuthStore((s) => s.setUser);
  const router = useRouter();

  const login = useCallback(async (identifier: string, password: string, keep = true) => {
    const u = await api.login(identifier, password, keep);
    setUser(u);
    return u;
  }, [setUser]);

  const signup = useCallback(async (input: Parameters<typeof api.signup>[0]) => {
    const u = await api.signup(input);
    setUser(u);
    return u;
  }, [setUser]);

  const logout = useCallback(async () => {
    await api.logout();
    setUser(null);
    useToast.getState().push("You are signed out");
    if (/^\/(checkout|cart|account|orders|invoices|wishlist)(\/|$)/.test(location.pathname)) router.push("/");
  }, [setUser, router]);

  return { user, status, login, signup, logout, requireAuth: (a: GateAction) => requireAuth(a), runPending };
}
