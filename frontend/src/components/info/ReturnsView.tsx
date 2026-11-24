"use client";

import { useState } from "react";
import { ReturnFlow, Tick } from "./ReturnsClient";

/** Hero buttons: both open the return flow (it asks for the order ID and checks the item against its return window). */
export function ReturnsHeroButtons({ buttons }: { buttons: { label: string; primary?: boolean }[] }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <div className="i-actions">
        {buttons.map((b) => (
          <button key={b.label} type="button" onClick={() => setOpen(true)} className={b.primary ? "h-12 rounded-control bg-brand px-6 text-[0.9375rem] font-bold text-white hover:bg-brand-hover" : "h-12 rounded-control border border-line bg-surface px-6 text-[0.9375rem] font-bold hover:border-brand"}>{b.label}</button>
        ))}
      </div>
      <ReturnFlow open={open} onOpenChange={setOpen} />
    </>
  );
}

/** "We accept" (green checks) and "We can't accept" (red x) side by side. */
export function ReturnsLists({ accept, reject }: { accept: { title: string; items: string[] }; reject: { title: string; items: string[] } }) {
  return (
    <section className="i-grid i-g2">
      {([[accept, true], [reject, false]] as const).map(([list, ok]) => (
        <div key={list.title} className="i-card">
          <h3 className="text-[1.0625rem] font-bold">{list.title}</h3>
          <ul className="mt-3 grid gap-2.5">
            {list.items.map((l) => <li key={l} className="flex gap-2.5 text-[0.875rem] text-muted"><Tick ok={ok} />{l}</li>)}
          </ul>
        </div>
      ))}
    </section>
  );
}
