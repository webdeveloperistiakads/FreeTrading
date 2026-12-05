"use client";

import { useAuthStore } from "./store";

/** The logged in person's first name, or "there" for a guest. */
export function useFirstName(): string {
  const name = useAuthStore((s) => s.user?.name);
  return name?.trim().split(/\s+/)[0] || "there";
}
