"use client";

import { destinationAfterLogin } from "@/lib/auth/AuthProvider";
import { runPending, type PendingResult } from "@/lib/auth/pendingAction";
import { useAuthStore } from "@/lib/auth/store";
import type { User } from "@/lib/auth/types";
import { useToast } from "@/components/ui/overlays";

/** After any successful log in or sign up: remember the user, run the saved action once, say hello. */
export function finishAuth(user: User, opts: { toast?: string | false } = {}): { result: PendingResult | null; dest: string | null } {
  useAuthStore.getState().setUser(user);
  const result = runPending();
  if (opts.toast !== false && !result?.addedToCart) useToast.getState().push(opts.toast ?? `Welcome back, ${user.name.split(" ")[0]}`);
  return { result, dest: destinationAfterLogin(result) };
}

/** The ?next= part to carry from /login to /signup and back. */
export const withNext = (path: string) => {
  if (typeof location === "undefined") return path;
  const n = new URLSearchParams(location.search).get("next");
  return n ? `${path}?next=${encodeURIComponent(n)}` : path;
};
