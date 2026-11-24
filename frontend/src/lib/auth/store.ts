"use client";

import { create } from "zustand";
import type { PendingAction, User } from "./types";

interface AuthState {
  user: User | null;
  status: "loading" | "guest" | "authed";
  gate: { open: boolean; action: PendingAction | null };
  setUser: (u: User | null) => void;
  openGate: (action: PendingAction | null) => void;
  closeGate: () => void;
}

/** Plain zustand store so non-React code (the add-to-cart helper) can ask "is anyone logged in?". */
export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  status: "loading",
  gate: { open: false, action: null },
  setUser: (user) => set({ user, status: user ? "authed" : "guest" }),
  openGate: (action) => set({ gate: { open: true, action } }),
  closeGate: () => set((s) => ({ gate: { ...s.gate, open: false } })),
}));
