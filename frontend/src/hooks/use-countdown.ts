'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api-client';

let offsetPromise: Promise<number> | null = null;

function serverClockOffset(): Promise<number> {
  offsetPromise ??= api.serverClockOffsetMs().catch(() => 0);
  return offsetPromise;
}

const TICK_MS = 1000;

/** Milliseconds left until `endsAt`, or null until mounted so the server and client markup agree. */
export function useCountdown(endsAt: string): number | null {
  const [remaining, setRemaining] = useState<number | null>(null);

  useEffect(() => {
    const end = new Date(endsAt).getTime();
    let offset = 0;
    const tick = () => setRemaining(Math.max(0, end - (Date.now() + offset)));

    tick();
    const timer = setInterval(tick, TICK_MS);
    void serverClockOffset().then((value) => {
      offset = value;
      tick();
    });
    return () => clearInterval(timer);
  }, [endsAt]);

  return remaining;
}

