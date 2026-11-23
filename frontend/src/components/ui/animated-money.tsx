"use client";

import { useEffect, useRef, useState } from "react";
import { Money } from "@/components/ui/money";

/** A price that counts to its new value in 300ms whenever the amount changes (no motion with prefers-reduced-motion). */
export function AnimatedMoney({ amount, className, duration = 300 }: { amount: number; className?: string; duration?: number }) {
  const [shown, setShown] = useState(amount);
  const from = useRef(amount);
  const raf = useRef(0);
  useEffect(() => {
    if (from.current === amount) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      from.current = amount;
      setShown(amount);
      return;
    }
    const start = performance.now();
    const a = from.current;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      const v = Math.round(a + (amount - a) * eased);
      from.current = v;
      setShown(v);
      if (t < 1) raf.current = requestAnimationFrame(tick);
    };
    raf.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf.current);
  }, [amount, duration]);
  return <Money amount={shown} className={className} />;
}
