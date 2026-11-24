"use client";

import { useId, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { MagnifyingGlass } from "@phosphor-icons/react";
import { articles, topicOf } from "@/lib/content/help";

/** Big help search with live results (title + topic), arrow-key navigation and popular chips. */
export function HelpSearch({ placeholder, button, chips }: { placeholder: string; button: string; chips: string[] }) {
  const router = useRouter();
  const [q, setQ] = useState("");
  const [active, setActive] = useState(0);
  const id = useId();
  const results = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return [];
    return articles.filter((a) => `${a.title} ${a.summary}`.toLowerCase().includes(s)).slice(0, 6);
  }, [q]);
  const go = (i: number) => {
    const a = results[i];
    if (a) router.push(`/help/${a.topic}/${a.slug}`);
  };
  const open = q.trim().length > 0;

  return (
    <div className="w-full max-w-[40rem] text-left">
      <div className="relative">
        <div className="flex h-[3.75rem] items-center gap-3 rounded-2xl border border-line bg-page pl-5 pr-2 focus-within:border-brand" style={{ boxShadow: "0 0 0 5px var(--brand-13)" }}>
          <MagnifyingGlass size="1.375rem" aria-hidden="true" className="shrink-0 text-muted" />
          <input
            value={q}
            onChange={(e) => { setQ(e.target.value); setActive(0); }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(results.length - 1, a + 1)); }
              else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
              else if (e.key === "Enter") { e.preventDefault(); go(active); }
              else if (e.key === "Escape") setQ("");
            }}
            role="combobox"
            aria-expanded={open && results.length > 0}
            aria-controls={`${id}-list`}
            aria-activedescendant={results[active] ? `${id}-${active}` : undefined}
            aria-label="Search the help centre"
            placeholder={placeholder}
            className="min-w-0 flex-1 bg-transparent text-[1rem] font-medium outline-none"
          />
          <button type="button" onClick={() => go(active)} className="h-[2.875rem] rounded-xl bg-brand px-5 text-[0.875rem] font-bold text-white hover:bg-brand-hover">{button}</button>
        </div>
        {open && (
          <ul id={`${id}-list`} role="listbox" className="absolute left-0 right-0 top-[4.25rem] z-20 overflow-hidden rounded-2xl border border-line bg-surface p-1.5 shadow-float">
            {results.length === 0 && <li className="px-4 py-3 text-[0.875rem] text-muted">No articles for “{q}”. Try “delivery” or “return”.</li>}
            {results.map((a, i) => (
              <li key={a.slug} id={`${id}-${i}`} role="option" aria-selected={i === active} onMouseEnter={() => setActive(i)} onClick={() => go(i)} className={`flex cursor-pointer items-center justify-between gap-3 rounded-xl px-4 py-2.5 ${i === active ? "bg-brand/10" : ""}`}>
                <span className="text-[0.9062rem] font-semibold">{a.title}</span>
                <span className="shrink-0 text-[0.75rem] font-semibold text-muted">{topicOf(a.topic)?.name}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        {chips.map((p) => (
          <button key={p} type="button" className="i-chip hover:border-brand" onClick={() => { setQ(p.split(" ").slice(-1)[0] ?? p); setActive(0); }}>{p}</button>
        ))}
      </div>
    </div>
  );
}
