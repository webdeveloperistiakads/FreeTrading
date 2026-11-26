"use client";

import { fetchSellerNotifications, fetchSellerStats } from "@/lib/api/seller";
import { ButtonLink } from "@/components/ui/button";
import { formatDate } from "@/lib/format";
import { allowed, useShop } from "./SellerShell";
import { Card, PageHead, useLoad } from "./parts";

function Figure({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-card border border-line bg-surface p-4">
      <div className="text-xs text-muted">{label}</div>
      <div className="mt-1 text-[1.5rem] font-extrabold">{value}</div>
    </div>
  );
}

const load = async () => {
  const [stats, notes] = await Promise.all([fetchSellerStats(), fetchSellerNotifications()]);
  return { stats, notes };
};

export function DashboardView() {
  const { shop } = useShop();
  const { data, placeholder } = useLoad(load);
  return (
    <>
      <PageHead title="Dashboard" text={`${shop.shop_name} · today and the last 30 days`} action={allowed(shop, "orders") ? <ButtonLink href="/seller/orders">Open orders</ButtonLink> : undefined} />
      {placeholder}
      {data && (
        <>
          {([["Today", data.stats.today], ["Last 30 days", data.stats.last_30_days]] as const).map(([title, f]) => (
            <section key={title} aria-label={title} className="space-y-3">
              <h2 className="text-[1.125rem]">{title}</h2>
              <div className="grid gap-3 sm:grid-cols-3">
                <Figure label="Orders" value={f.orders} />
                <Figure label="Sales" value={f.sales_display ?? "Hidden"} />
                <Figure label="Average order" value={f.average_order_display ?? "Hidden"} />
              </div>
            </section>
          ))}
          <div className="grid gap-3 sm:grid-cols-2">
            <Figure label="Waiting for you to confirm" value={data.stats.pending_to_confirm} />
            <Figure label="Variants running low" value={data.stats.low_stock_count} />
          </div>
          <Card title="Messages">
            {data.notes.length === 0 ? <p className="text-sm text-muted">No messages yet.</p> : (
              <ul className="divide-y divide-line">
                {data.notes.map((n) => (
                  <li key={n.id} className="flex flex-wrap justify-between gap-2 py-2.5 text-sm"><span className="min-w-0 flex-1">{n.text}</span><span className="text-xs text-muted">{formatDate(n.created_at)}</span></li>
                ))}
              </ul>
            )}
          </Card>
        </>
      )}
    </>
  );
}
