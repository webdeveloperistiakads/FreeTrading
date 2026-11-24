"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Plus } from "@phosphor-icons/react";

/** Accordion: one item open at a time; height animates through grid-rows 0fr -> 1fr. */
export function Faq({ items, firstOpen = false }: { items: { q: string; a: string }[]; firstOpen?: boolean }) {
  const [open, setOpen] = useState<number | null>(firstOpen ? 0 : null);
  const id = useId();
  return (
    <div className="i-faq">
      {items.map((it, i) => (
        <div key={it.q} className="i-faq-item" data-open={open === i}>
          <button type="button" className="i-faq-q" aria-expanded={open === i} aria-controls={`${id}-${i}`} onClick={() => setOpen(open === i ? null : i)}>
            {it.q}
            <span className="i-faq-plus"><Plus size="0.875rem" weight="bold" aria-hidden="true" /></span>
          </button>
          <div id={`${id}-${i}`} role="region" className="i-faq-a">
            <div><p>{it.a}</p></div>
          </div>
        </div>
      ))}
    </div>
  );
}

/** Adds data-in once it scrolls into view, so children with .i-rise animate in one after another. */
export function Stagger({ children, className }: { children: React.ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const items = Array.from(el.querySelectorAll<HTMLElement>(".i-rise"));
    items.forEach((n, i) => n.style.setProperty("--i", String(i)));
    const io = new IntersectionObserver((es) => {
      if (es.some((e) => e.isIntersecting)) {
        items.forEach((n) => n.setAttribute("data-in", "true"));
        io.disconnect();
      }
    }, { threshold: 0.15 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return <div ref={ref} className={className}>{children}</div>;
}

/** Counts up to `to` when it enters the viewport (1.2 s). */
export function CountUp({ to, decimals = 0, suffix = "" }: { to: number; decimals?: number; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const [v, setV] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) { setV(to); return; }
    let raf = 0;
    const io = new IntersectionObserver(([e]) => {
      if (!e?.isIntersecting) return;
      io.disconnect();
      const t0 = performance.now();
      const tick = (t: number) => {
        const p = Math.min(1, (t - t0) / 1200);
        setV(to * (1 - Math.pow(1 - p, 3)));
        if (p < 1) raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
    });
    io.observe(el);
    return () => { io.disconnect(); cancelAnimationFrame(raf); };
  }, [to]);
  const shown = decimals ? v.toFixed(decimals) : Math.round(v).toLocaleString("en-US");
  return <span ref={ref}>{shown}{suffix}</span>;
}

/** Opens the Freya AI chat widget (it listens for this event). */
export function openChat() {
  (window as Window & { __ftChatWanted?: boolean }).__ftChatWanted = true;
  window.dispatchEvent(new Event("ft-open-chat"));
}

/** "Download PDF": opens the browser's print dialog, where Save as PDF is one click. */
export function PrintChip({ label }: { label: string }) {
  return (
    <button type="button" className="i-chip brand" aria-label={label} onClick={() => window.print()}>
      Download PDF
    </button>
  );
}
