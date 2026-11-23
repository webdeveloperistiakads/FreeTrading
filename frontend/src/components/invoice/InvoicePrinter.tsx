"use client";

import { useEffect, useRef, useState } from "react";
import { InvoiceSheet } from "@/components/invoice/InvoiceSheet";
import type { InvoiceDocument } from "@/lib/invoice/model";
import "./invoice.css";

/**
 * Plays the "print-out" once: the paper slides out of a slot, the sections fade up, the total counts up, the signature writes
 * itself and the stamp presses on. It starts when the invoice scrolls into view (threshold 0.15) and never before
 * `startAfterMs` (the thank-you animation has to finish first). With animate={false} (the account page) there is a plain fade.
 * prefers-reduced-motion: the finished invoice at once.
 */
export function InvoicePrinter({ invoice, animate = true, startAfterMs = 2100 }: { invoice: InvoiceDocument; animate?: boolean; startAfterMs?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const [go, setGo] = useState(false);
  const [total, setTotal] = useState(invoice.total);

  useEffect(() => {
    const el = ref.current;
    if (!el || !animate) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      setGo(true);
      return;
    }
    let raf = 0;
    let timer = 0;
    let io: IntersectionObserver | undefined;
    const start = () => {
      setGo(true);
      setTotal(0);
      const t0 = performance.now() + 1600;
      const target = invoice.total;
      const step = (t: number) => {
        const k = Math.min(1, Math.max(0, (t - t0) / 900));
        setTotal(Math.round(target * (1 - Math.pow(1 - k, 3)) * 100) / 100);
        if (k < 1) raf = requestAnimationFrame(step);
      };
      raf = requestAnimationFrame(step);
    };
    timer = window.setTimeout(() => {
      io = new IntersectionObserver((entries, o) => {
        if (entries[0]?.isIntersecting) {
          start();
          o.disconnect();
        }
      }, { threshold: 0.15 });
      io.observe(el);
    }, startAfterMs);
    const onBeforePrint = () => setTotal(invoice.total);
    window.addEventListener("beforeprint", onBeforePrint);
    return () => {
      window.clearTimeout(timer);
      io?.disconnect();
      cancelAnimationFrame(raf);
      window.removeEventListener("beforeprint", onBeforePrint);
    };
  }, [animate, startAfterMs, invoice.total]);

  if (!animate) {
    return (
      <div className="inv-static-wrap">
        <InvoiceSheet invoice={invoice} />
      </div>
    );
  }
  return (
    <div ref={ref} className={`inv-printer${go ? " go" : ""}`}>
      <div className="inv-slot" aria-hidden="true" />
      <div className="inv-feed">
        <InvoiceSheet invoice={invoice} grandTotal={total} />
      </div>
    </div>
  );
}
