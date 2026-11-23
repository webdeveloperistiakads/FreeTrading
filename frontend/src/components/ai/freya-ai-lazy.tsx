"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";

// The chat widget is large and not needed for the first paint, so it loads after the page is idle.
const FreyaAI = dynamic(() => import("@/components/ai/freya-ai").then((m) => m.FreyaAI), { ssr: false });

export function FreyaAILazy() {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const w = window as Window & { requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number };
    if (w.requestIdleCallback) {
      const id = w.requestIdleCallback(() => setReady(true), { timeout: 3000 });
      return () => (window as Window & { cancelIdleCallback?: (n: number) => void }).cancelIdleCallback?.(id);
    }
    const id = setTimeout(() => setReady(true), 1500);
    return () => clearTimeout(id);
  }, []);
  return ready ? <FreyaAI /> : null;
}
