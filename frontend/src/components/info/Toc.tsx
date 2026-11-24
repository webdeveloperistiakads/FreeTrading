"use client";

import { useEffect, useRef, useState } from "react";
import { CaretDown } from "@phosphor-icons/react";

/** Sticky table of contents: the active item follows the scroll, a bar fills as you read, clicks scroll smoothly. On mobile it is an "On this page" dropdown. */
export function Toc({ items, label = "On this page" }: { items: { id: string; title: string }[]; label?: string }) {
  const [active, setActive] = useState(items[0]?.id ?? "");
  const [open, setOpen] = useState(false);
  const bar = useRef<HTMLElement>(null);

  useEffect(() => {
    const secs = items.map((i) => document.getElementById(i.id)).filter(Boolean) as HTMLElement[];
    const pick = () => {
      let cur = secs[0]?.id ?? "";
      for (const el of secs) if (el.getBoundingClientRect().top <= 140) cur = el.id;
      if (innerHeight + scrollY >= document.documentElement.scrollHeight - 4) cur = secs[secs.length - 1]?.id ?? cur;
      setActive(cur);
    };
    const art = document.querySelector<HTMLElement>(".i-article");
    let raf = 0;
    const onScroll = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        pick();
        if (!art) return;
        const r = art.getBoundingClientRect();
        const p = Math.min(1, Math.max(0, (innerHeight * 0.4 - r.top) / Math.max(1, r.height - innerHeight * 0.2)));
        document.querySelectorAll<HTMLElement>(".i-progress").forEach((b) => b.style.setProperty("--p", String(p)));
      });
    };
    onScroll();
    addEventListener("scroll", onScroll, { passive: true });
    return () => { removeEventListener("scroll", onScroll); cancelAnimationFrame(raf); };
  }, [items]);

  const go = (e: React.MouseEvent, id: string) => {
    e.preventDefault();
    setOpen(false);
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    document.getElementById(id)?.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
    history.replaceState(null, "", `#${id}`);
    setActive(id);
  };

  const list = (
    <ol>
      {items.map((it, i) => (
        <li key={it.id}>
          <a href={`#${it.id}`} aria-current={active === it.id} onClick={(e) => go(e, it.id)}><b>{String(i + 1).padStart(2, "0")}</b>{it.title}</a>
        </li>
      ))}
    </ol>
  );

  return (
    <>
      <nav className="i-toc" aria-label={label} ref={bar}>
        {list}
        <div className="i-progress" role="presentation"><i /></div>
      </nav>
      <div className="i-toc-m i-card !p-2">
        <button type="button" className="flex w-full items-center justify-between px-3 py-2 text-[0.875rem] font-bold" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
          {label}
          <CaretDown size="1rem" aria-hidden="true" style={{ transform: open ? "rotate(180deg)" : undefined, transition: "transform .3s" }} />
        </button>
        {open && <div className="i-toc" style={{ position: "static", display: "block" }}>{list}</div>}
        <div className="i-progress" role="presentation"><i /></div>
      </div>
    </>
  );
}
