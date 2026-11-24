"use client";

import { Link } from "@/lib/view-transitions";
import { useEffect, useRef, useState } from "react";
import { MagnifyingGlass } from "@/components/ui/icons";
import { CapsuleSpinner } from "@/components/loading/CapsuleSpinner";
import { medicines, type Medicine } from "@/mock/medicines";
import { HighlightText } from "@/components/ui/dropdown";
import "./pharmacy.css";

const matches = (m: Medicine, q: string) => [m.brand, m.generic, m.manufacturer].some((x) => x.toLowerCase().includes(q));

/** The big pharmacy search: name, generic name or brand. Suggestions use the shared style, with the capsule spinner while "searching". */
export function MedicineSearch({ query, onQuery }: { query: string; onQuery: (q: string) => void }) {
  const [text, setText] = useState(query);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [found, setFound] = useState<Medicine[]>([]);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => setText(query), [query]);
  useEffect(() => {
    const q = text.trim().toLowerCase();
    if (!q) {
      setFound([]);
      setBusy(false);
      return;
    }
    setBusy(true);
    const id = setTimeout(() => {
      setFound(medicines.filter((m) => matches(m, q)).slice(0, 6));
      setBusy(false);
    }, 380);
    return () => clearTimeout(id);
  }, [text]);
  useEffect(() => {
    const out = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", out);
    return () => document.removeEventListener("pointerdown", out);
  }, []);

  const q = text.trim();
  return (
    <div className="mp-search" ref={box}>
      <form role="search" onSubmit={(e) => { e.preventDefault(); setOpen(false); onQuery(q); }}>
        <MagnifyingGlass size="1.25rem" aria-hidden="true" />
        <input value={text} onChange={(e) => { setText(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)} placeholder="Search medicine, generic name or brand" aria-label="Search medicine" autoComplete="off" />
        <button type="submit">Search</button>
      </form>
      {open && q && (
        <div className="mp-results" role="listbox" aria-label="Medicine suggestions">
          {busy ? (
            <div className="mp-note" role="status"><CapsuleSpinner size="1.125rem" />Searching medicine for “{q}”…</div>
          ) : found.length === 0 ? (
            <div className="mp-note">No medicine found for “{q}”.</div>
          ) : (
            found.map((m) => (
              <Link key={m.id} href={`/p/${m.slug}`} role="option" aria-selected={false}>
                <span><HighlightText text={m.brand} query={q} /> <span style={{ color: "var(--muted)" }}>{m.strength}</span></span>
                <span style={{ color: "var(--muted)", fontSize: 12.5 }}><HighlightText text={m.generic} query={q} /></span>
              </Link>
            ))
          )}
        </div>
      )}
    </div>
  );
}
