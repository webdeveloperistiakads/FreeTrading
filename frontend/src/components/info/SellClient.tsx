"use client";

import { useEffect, useRef, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { groupSouthAsian } from "@/lib/format";
import { sellPage } from "@/lib/content/footer-pages";
import { useSiteInfo } from "@/components/site-info";
import { commissionPercent } from "@/lib/company";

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

/** One flat commission, from the backend's setting; there is no monthly fee. */
export function EarningsCalculator() {
  const info = useSiteInfo();
  const [aov, setAov] = useState<number>(calc.aov.value);
  const [orders, setOrders] = useState<number>(calc.orders.value);
  const sales = aov * orders;
  const commission = Math.round((sales * info.commission_rate_bps) / 10_000);
  const net = sales - commission;
  const tNet = useTween(net), tSales = useTween(sales), tCom = useTween(commission);
  return (
    <div className="grid overflow-hidden rounded-3xl border border-line bg-surface md:grid-cols-2">
      <div className="grid content-start gap-6 p-6 md:p-8">
        <Range label={calc.aov.label} min={calc.aov.min} max={calc.aov.max} step={calc.aov.step} value={aov} onChange={setAov} fmt={bdt} />
        <Range label={calc.orders.label} min={calc.orders.min} max={calc.orders.max} step={calc.orders.step} value={orders} onChange={setOrders} fmt={(n) => n.toLocaleString("en-US")} />
      </div>
      <div className="grid content-start gap-4 bg-[var(--faint)] p-6 md:p-8" aria-live="polite">
        <div>
          <div className="text-[0.8125rem] font-semibold text-muted">{calc.result}</div>
          <div className="text-[2.75rem] font-extrabold leading-tight tracking-tight text-[var(--ok)]" data-net>{net < 0 ? "−" : ""}{bdt(tNet)}</div>
        </div>
        <dl className="grid gap-2 text-[0.875rem]">
          <div className="flex justify-between"><dt className="text-muted">{calc.sales}</dt><dd className="font-semibold">{bdt(tSales)}</dd></div>
          <div className="flex justify-between"><dt className="text-muted">{calc.commission} ({commissionPercent(info)}%)</dt><dd className="font-semibold">− {bdt(tCom)}</dd></div>
          <div className="flex justify-between"><dt className="text-muted">{calc.monthlyFee}</dt><dd className="font-semibold">{calc.noFee}</dd></div>
        </dl>
        <Link href="/seller/login" className="mt-1 inline-flex h-12 items-center justify-center rounded-control bg-brand text-[0.9375rem] font-bold text-white hover:bg-brand-hover">{calc.button}</Link>
      </div>
    </div>
  );
}
