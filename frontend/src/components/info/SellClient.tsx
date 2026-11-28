"use client";

import { useEffect, useRef, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { groupSouthAsian } from "@/lib/format";
import { plansPage, sellPage } from "@/lib/content/footer-pages";
import type { PlanContent } from "./plan-types";

const calc = sellPage.calc;

/** Eases a number toward its target (about 350 ms) so live results feel smooth. */
function useTween(target: number) {
  const [v, setV] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) { setV(target); from.current = target; return; }
    const a = from.current, t0 = performance.now();
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / 350);
      const cur = a + (target - a) * (1 - Math.pow(1 - p, 3));
      setV(cur); from.current = cur;
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  return Math.round(v);
}
const bdt = (n: number) => `৳${groupSouthAsian(Math.abs(n))}`;

function Range({ label, min, max, step, value, onChange, fmt }: { label: string; min: number; max: number; step: number; value: number; onChange: (n: number) => void; fmt: (n: number) => string }) {
  const pct = ((value - min) / (max - min)) * 100;
  return (
    <label className="grid gap-2">
      <span className="flex items-baseline justify-between text-[0.8438rem] font-semibold">{label}<b className="text-[1rem] text-brand">{fmt(value)}</b></span>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} className="i-range" style={{ "--pct": `${pct}%` } as React.CSSProperties} />
    </label>
  );
}

/** `live` are the plans of the API; the built-in ones are only for a site that runs without it. */
export function EarningsCalculator({ live }: { live?: PlanContent[] }) {
  const plans: PlanContent[] = live ?? plansPage.plans;
  const [aov, setAov] = useState<number>(calc.aov.value);
  const [orders, setOrders] = useState<number>(calc.orders.value);
  const [planId, setPlanId] = useState(plans[1]?.id ?? plans[0]?.id);
  const plan = plans.find((p) => p.id === planId) ?? plans[0];
  const sales = aov * orders;
  const commission = Math.round((sales * (plan?.commission ?? 0)) / 100);
  const net = sales - commission - (plan?.monthly ?? 0);
  const tNet = useTween(net), tSales = useTween(sales), tCom = useTween(commission);
  if (!plan) return <p className="text-sm text-muted">Seller plans could not be loaded. Try again in a moment.</p>;
  return (
    <div className="grid overflow-hidden rounded-3xl border border-line bg-surface md:grid-cols-2">
      <div className="grid content-start gap-6 p-6 md:p-8">
        <Range label={calc.aov.label} min={calc.aov.min} max={calc.aov.max} step={calc.aov.step} value={aov} onChange={setAov} fmt={bdt} />
        <Range label={calc.orders.label} min={calc.orders.min} max={calc.orders.max} step={calc.orders.step} value={orders} onChange={setOrders} fmt={(n) => n.toLocaleString("en-US")} />
        <div role="radiogroup" aria-label="Plan" className="flex flex-wrap gap-2">
          {plans.map((p) => (
            <button key={p.id} type="button" role="radio" aria-checked={planId === p.id} onClick={() => setPlanId(p.id)} className="i-chip h-10 px-4" style={planId === p.id ? { borderColor: "var(--brand)", background: "var(--brand-13)", color: "var(--brand)" } : undefined}>
              {p.name} {p.commission}%
            </button>
          ))}
        </div>
      </div>
      <div className="grid content-start gap-4 bg-[var(--faint)] p-6 md:p-8" aria-live="polite">
        <div>
          <div className="text-[0.8125rem] font-semibold text-muted">{calc.result}</div>
          <div className="text-[2.75rem] font-extrabold leading-tight tracking-tight text-[var(--ok)]" data-net>{net < 0 ? "−" : ""}{bdt(tNet)}</div>
        </div>
        <dl className="grid gap-2 text-[0.875rem]">
          <div className="flex justify-between"><dt className="text-muted">{calc.sales}</dt><dd className="font-semibold">{bdt(tSales)}</dd></div>
          <div className="flex justify-between"><dt className="text-muted">{calc.commission} ({plan.commission}%)</dt><dd className="font-semibold">− {bdt(tCom)}</dd></div>
          <div className="flex justify-between"><dt className="text-muted">{calc.planFee}</dt><dd className="font-semibold">{plan.monthly ? `− ${bdt(plan.monthly)}` : plansPage.free}</dd></div>
        </dl>
        <Link href="/seller/login" className="mt-1 inline-flex h-12 items-center justify-center rounded-control bg-brand text-[0.9375rem] font-bold text-white hover:bg-brand-hover">{calc.button}</Link>
      </div>
    </div>
  );
}
