'use client';

import { create } from 'zustand';
import { COOKIE_MAX_AGE_SECONDS, DEFAULT_ZONE, ZONE_COOKIE } from '@/lib/constants';
import type { Zone, ZoneCode } from '@/types/api';

interface ZoneState {
  code: ZoneCode;
  zones: Zone[];
  init: (zones: Zone[]) => void;
  choose: (code: ZoneCode) => void;
}

function readZoneCookie(): ZoneCode | null {
  const match = document.cookie.match(new RegExp(`(?:^|; )${ZONE_COOKIE}=([^;]*)`));
  return (match?.[1] as ZoneCode | undefined) ?? null;
}

/**
 * The homepage is static ISR, so its HTML carries the default zone's fee (business-rule.md §3). A shopper
 * who picked another zone gets the right fee and ETA from this store after hydration.
 */
export const useZoneStore = create<ZoneState>((set) => ({
  code: DEFAULT_ZONE,
  zones: [],
  init: (zones) => {
    const saved = readZoneCookie();
    set({ zones, code: zones.some((zone) => zone.code === saved) ? (saved as ZoneCode) : DEFAULT_ZONE });
  },
  choose: (code) => {
    document.cookie = `${ZONE_COOKIE}=${code}; path=/; max-age=${COOKIE_MAX_AGE_SECONDS}; samesite=lax`;
    set({ code });
  },
}));
