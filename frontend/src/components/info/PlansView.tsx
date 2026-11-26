"use client";

import { useEffect, useRef, useState } from "react";
import { Check, X } from "@phosphor-icons/react";
import { Link } from "@/lib/view-transitions";
import { InfoPageLayout } from "./InfoPageLayout";
import { FaqSection } from "./sections";
import { plansPage as c } from "@/lib/content/footer-pages";
import { groupSouthAsian } from "@/lib/format";
import type { PlanContent } from "./plan-types";

function Price({ to }: { to: number }) {
  const [v, setV] = useState(to);
  const from = useRef(to);
  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) { setV(to); from.current = to; return; }
    const a = from.current, t0 = performance.now();
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / 400);
      const cur = a + (to - a) * (1 - Math.pow(1 - p, 3));
      setV(cur); from.current = cur;
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [to]);
  return <>{groupSouthAsian(Math.round(v))}</>;
}


export function PlansView({ live }: { live?: PlanContent[] }) {
  const [yearly, setYearly] = useState(false);
  const plans: PlanContent[] = live ?? c.plans;
  const compare: string[][] = live
    ? [
        ["Monthly fee", ...live.map((p) => (p.monthly ? `৳${groupSouthAsian(p.monthly)}` : c.free))],
        ["Commission", ...live.map((p) => `${p.commission}%`)],
        ["Products", ...live.map((p) => (p.productLimit ? String(p.productLimit) : "Unlimited"))],
      ]
    : c.compare;
  const heads = live ? live.map((p) => p.name) : c.compareHead.slice(1);
  // the server bills by the month, so there is no yearly price to switch to
  const toggle = live ? undefined : (
    <div role="group" aria-label="Billing period" className="inline-flex rounded-full border border-line bg-page p-1">
      {([[false, c.toggle.monthly], [true, c.toggle.yearly]] as const).map(([y, l]) => (
        <button key={l} type="button" aria-pressed={yearly === y} onClick={() => setYearly(y)} className="inline-flex h-10 items-center rounded-full px-5 text-[0.875rem] font-bold transition-colors" style={yearly === y ? { background: "var(--brand)", color: "#fff" } : { color: "var(--muted)" }}>{l}</button>
      ))}
    </div>
  );
  return (
    <InfoPageLayout meta={c.meta} extra={toggle}>
      <div className="grid items-center gap-5 pt-3 md:grid-cols-3">
        {plans.map((p) => {
          const popular = !!p.badge;
          const price = yearly && p.yearly !== undefined ? p.yearly : p.monthly;
          return (
            <section key={p.id} aria-label={`${p.name} plan`} className={`i-card relative grid gap-5 !p-7 ${popular ? "md:-translate-y-2.5" : ""}`} style={popular ? { borderColor: "var(--brand)", background: "linear-gradient(180deg, var(--brand-13), transparent 38%), var(--surface)", boxShadow: "0 24px 60px -24px rgba(248,107,27,.55)" } : undefined}>
              {p.badge && <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-brand px-3 py-1 text-[0.6875rem] font-extrabold tracking-wider text-white">{p.badge}</span>}
              <div>
                <h2 className="text-[1.25rem] font-extrabold">{p.name}</h2>
                <p className="text-[0.8438rem] text-muted">{p.tagline}</p>
              </div>
              <div>
                <div className="flex items-baseline gap-1.5"><span className="text-[2.5rem] font-extrabold leading-none tracking-tight">{p.monthly === 0 ? c.free : <>৳<Price to={price} /></>}</span>{p.monthly > 0 && <span className="text-[0.8438rem] text-muted">{c.perMonth}</span>}</div>
                <div className="mt-1 text-[0.875rem] font-semibold text-brand">{p.commission}% commission</div>
              </div>
              <Link href="/seller/login" className="inline-flex h-12 items-center justify-center rounded-control text-[0.9375rem] font-bold" style={popular ? { background: "var(--brand)", color: "#fff" } : { border: "1px solid var(--border)" }}>{p.button}</Link>
              <ul className="grid gap-2.5">
                {p.included.map((f) => (
                  <li key={f} className="flex items-center gap-2.5 text-[0.875rem]"><Check size="1rem" weight="bold" className="shrink-0 text-[var(--ok)]" aria-label="Included" />{f}</li>
                ))}
                {p.excluded.map((f) => (
                  <li key={f} className="flex items-center gap-2.5 text-[0.875rem]" style={{ color: "var(--muted)", opacity: 0.7 }}><X size="0.9375rem" className="shrink-0" aria-label="Not included" />{f}</li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>

      <section className="grid gap-4">
        <h2 className="i-h2">{c.compareHeading}</h2>
        <div className="overflow-x-auto rounded-2xl border border-line bg-surface">
          <table className="w-full min-w-[34rem] border-collapse text-left text-[0.875rem]">
            <thead>
              <tr>
                <th className="bg-surface p-4"><span className="sr-only">Feature</span></th>
                {heads.map((h, i) => <th key={h} scope="col" className="p-4 text-center font-extrabold" style={{ background: i === 1 ? "color-mix(in srgb, var(--brand) 12%, var(--surface))" : "var(--surface)" }}>{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {compare.map((r) => (
                <tr key={r[0]} className="border-t border-line">
                  <th scope="row" className="p-4 font-semibold">{r[0]}</th>
                  {r.slice(1).map((v, i) => <td key={i} className="p-4 text-center" style={i === 1 ? { background: "color-mix(in srgb, var(--brand) 7%, transparent)" } : undefined}>{v}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <FaqSection heading={c.faqHeading} items={c.faq} />
    </InfoPageLayout>
  );
}
