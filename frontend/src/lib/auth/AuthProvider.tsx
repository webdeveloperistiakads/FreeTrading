"use client";

import { useCallback, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useToast } from "@/components/ui/overlays";
import * as api from "./mockApi";
import { requireAuth, type GateAction } from "./gate";
import { runPending, type PendingResult } from "./pendingAction";
import { useAuthStore } from "./store";

/** Reads the session once on load and keeps tabs in sync. Mount once in the root layout. */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const setUser = useAuthStore((s) => s.setUser);
  useEffect(() => {
    setUser(api.getSession());
    const onStorage = (e: StorageEvent) => { if (e.key === "freya-session") setUser(api.getSession()); };
    addEventListener("storage", onStorage);
    return () => removeEventListener("storage", onStorage);
  }, [setUser]);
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
