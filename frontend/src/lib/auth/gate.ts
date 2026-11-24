"use client";

import { savePending } from "./pendingAction";
import { useAuthStore } from "./store";
import type { PendingAction } from "./types";

export type GateAction = Omit<PendingAction, "returnTo"> & { returnTo?: string };

/**
 * Call before a protected action. Logged in: returns true, carry on. Guest: saves the action, opens the
 * "Log in to continue" pop-up over the current page and returns false. The action finishes after login.
 */
export function requireAuth(action: GateAction): boolean {
  if (useAuthStore.getState().user) return true;
  const full: PendingAction = { ...action, returnTo: action.returnTo ?? `${location.pathname}${location.search}` };
  savePending(full);
  useAuthStore.getState().openGate(full);
  return false;
}

export const isLoggedIn = () => Boolean(useAuthStore.getState().user);
