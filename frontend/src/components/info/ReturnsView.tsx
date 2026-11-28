"use client";

import { Link } from "@/lib/view-transitions";
import { Tick } from "./ReturnsClient";

/** Hero buttons: a return is started from the account, which lists what can still be returned (guests are asked to log in). */
export function ReturnsHeroButtons({ buttons }: { buttons: { label: string; primary?: boolean }[] }) {
  return (
    <div className="i-actions">
      {buttons.map((b) => (
        <Link key={b.label} href="/account/returns" className={b.primary ? "inline-flex h-12 items-center rounded-control bg-brand px-6 text-[0.9375rem] font-bold text-white hover:bg-brand-hover" : "inline-flex h-12 items-center rounded-control border border-line bg-surface px-6 text-[0.9375rem] font-bold hover:border-brand"}>{b.label}</Link>
      ))}
    </div>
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
