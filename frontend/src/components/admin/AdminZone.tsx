"use client";

import { setAdminZone } from "@/config/admin";

/**
 * Remembers the panel's private addresses, which the server read from the request. Set while
 * rendering, before any panel screen below draws a link or makes a call.
 */
export function AdminZone({ base, api, children }: { base: string; api: string; children: React.ReactNode }) {
  setAdminZone({ base, api });
  return children;
}
