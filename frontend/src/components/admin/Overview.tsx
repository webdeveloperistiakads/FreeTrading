"use client";

import { useCallback, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { downloadCsv, getReport, listAudit, listPayouts, listProducts, listRefunds, listShops, type Report } from "@/lib/api/admin";
import { Button } from "@/components/ui/button";
import { TextInput, Select } from "@/components/forms";
import { adminLink } from "@/config/admin";
import { Card, PageHead, useAction, useLoad } from "@/components/seller/parts";
import { Filter, Table, usePages, when } from "./kit";

const dhakaDay = (daysAgo = 0) => new Date(Date.now() - daysAgo * 86_400_000).toLocaleDateString("en-CA", { timeZone: "Asia/Dhaka" });
const PERIODS: Record<string, number> = { Today: 0, "7 days": 6, "30 days": 29 };
const STATUSES: [string, string][] = [["pending", "Pending"], ["confirmed", "Confirmed"], ["packed", "Packed"], ["handed_to_courier", "With courier"], ["out_for_delivery", "Out for delivery"], ["delivered", "Delivered"], ["delivery_failed", "Failed"], ["returned_to_seller", "Returned"], ["cancelled", "Cancelled"]];

function Figure({ label, value, note }: { label: string; value: string | number; note?: string }) {
  return (
    <div className="rounded-card border border-line bg-surface p-4">
      <div className="text-xs text-muted">{label}</div>
      <div className="mt-1 text-[1.6rem] font-extrabold">{value}</div>
      {note && <div className="text-xs text-muted">{note}</div>}
    </div>
  );
}

function Figures({ r }: { r: Report }) {
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <Figure label="GMV" value={r.gmv_display} note="Orders placed, without cancelled" />
        <Figure label="Orders" value={r.orders} note={`${r.parcels} parcels`} />
        <Figure label="Commission earned" value={r.commission_display} note="On delivered parcels" />
        <Figure label="Delivered" value={`${r.delivered_rate}%`} note="of parcels" />
        <Figure label="Cancelled" value={`${r.cancelled_rate}%`} note="of parcels" />
      </div>
      <ul className="flex flex-wrap gap-2" aria-label="Parcels by status">
        {STATUSES.map(([key, label]) => (
          <li key={key} className="flex min-w-[8.5rem] flex-1 items-center justify-between gap-3 rounded-card border border-line bg-surface px-4 py-3 text-sm"><span>{label}</span><b>{r.parcels_by_status[key] ?? 0}</b></li>
        ))}
      </ul>
    </>
  );
}

/** What is waiting for a person. Counts above 20 show as "20+". */
async function waiting() {
  const count = (page: { items: unknown[]; next_cursor?: string | null }) => `${page.items.length}${page.next_cursor ? "+" : ""}`;
  const [shops, products, refunds, payouts] = await Promise.all([listShops("in_review"), listProducts("pending_review"), listRefunds("pending"), listPayouts("pending")]);
  return [
    ["Sellers awaiting approval", "Documents to check", count(shops), "sellers"],
    ["Products awaiting review", "Moderation queue", count(products), "products"],
    ["Refunds to pay", "Pay by hand, then mark processed", count(refunds), "refunds"],
    ["Payouts to pay", "Pay by hand, then mark paid", count(payouts), "payouts"],
  ] as const;
}

export function Dashboard() {
  const [period, setPeriod] = useState("Today");
  const load = useCallback(() => getReport(dhakaDay(PERIODS[period]), dhakaDay()), [period]);
  const report = useLoad(load);
  const todo = useLoad(waiting);
  return (
    <>
      <PageHead title="Dashboard" text={`${new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Asia/Dhaka" })} · Asia/Dhaka`}
        action={<Filter label="Period" choices={Object.fromEntries(Object.keys(PERIODS).map((k) => [k, k]))} value={period} onChange={(v) => { report.setData(null); setPeriod(v); }} />} />
      {report.placeholder}
      {report.data && <Figures r={report.data} />}
      <Card title="Needs action">
        {todo.placeholder}
        {todo.data && (
          <ul className="divide-y divide-line">
            {todo.data.map(([title, hint, n, page]) => (
              <li key={title}>
                <Link href={adminLink(page)} className="flex items-center justify-between gap-3 py-3 hover:text-brand">
                  <span><b className="block text-sm">{title}</b><span className="text-xs text-muted">{hint}</span></span>
                  <span data-count={page} className="min-w-9 rounded-lg bg-page px-2.5 py-1 text-center text-sm font-bold">{n}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}

export function Reports() {
  const [from, setFrom] = useState(dhakaDay(29));
  const [to, setTo] = useState(dhakaDay());
  const [range, setRange] = useState({ from, to });
  const load = useCallback(() => getReport(range.from, range.to), [range]);
  const { data, setData, placeholder } = useLoad(load);
  const { busy, run } = useAction();
  return (
    <>
      <PageHead title="Reports" text="Both days are included, in Dhaka time. At most one year." />
      <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); setData(null); setRange({ from, to }); }}>
        <TextInput label="From" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
        <TextInput label="To" type="date" value={to} onChange={(e) => setTo(e.target.value)} />
        <Button type="submit">Show</Button>
        <Button type="button" variant="outline" loading={busy === "orders"} onClick={() => void run("orders", () => downloadCsv("orders", range.from, range.to))}>Orders CSV</Button>
        <Button type="button" variant="outline" loading={busy === "ledger"} onClick={() => void run("ledger", () => downloadCsv("ledger", range.from, range.to))}>Ledger CSV</Button>
      </form>
      {placeholder}
      {data && (
        <>
          <Figures r={data} />
          <div className="grid gap-6 lg:grid-cols-2 [&>*]:min-w-0">
            {([["Top categories", data.top_categories], ["Top sellers", data.top_sellers]] as const).map(([title, rows]) => (
              <Card key={title} title={title}>
                <Table rows={rows} rowKey={(r) => r.name} empty="No sales in this period." columns={[{ head: "Name", cell: (r) => r.name }, { head: "Sales", cell: (r) => <b>{r.sales_display}</b>, className: "text-right" }]} />
              </Card>
            ))}
          </div>
        </>
      )}
    </>
  );
}

const ENTITIES = ["All", "seller", "product", "order", "seller_order", "refund", "payout", "payout_run", "payout_account", "seller_plan", "user", "coupon", "flash_sale", "banner", "home_section", "page", "category", "brand"];

export function AuditLog() {
  const [entity, setEntity] = useState("All");
  const load = useCallback((cursor?: string) => listAudit({ entity_type: entity === "All" ? undefined : entity }, cursor), [entity]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Audit log" text="Who did what, newest first. Entries cannot be changed here." />
      <div className="max-w-xs"><Select label="What it was about" value={entity} onValueChange={setEntity} options={ENTITIES.map((e) => ({ value: e, label: e.replace(/_/g, " ") }))} /></div>
      {placeholder ?? (
        <Table rows={items} rowKey={(r) => r.id} columns={[
          { head: "When", cell: (r) => <span className="whitespace-nowrap">{when(r.created_at)}</span> },
          { head: "Who", cell: (r) => <>{r.actor_role ?? "system"}<span className="block text-xs text-muted">{r.ip ?? ""}</span></> },
          { head: "Action", cell: (r) => <b>{r.action}</b> },
          { head: "On", cell: (r) => <>{r.entity_type}<span className="block max-w-[14rem] truncate text-xs text-muted">{r.entity_id}</span></> },
          { head: "Change", cell: (r) => (
            <details><summary className="cursor-pointer text-brand">Show</summary><pre className="mt-2 max-w-[28rem] overflow-auto whitespace-pre-wrap text-xs">{JSON.stringify({ before: r.before, after: r.after }, null, 2)}</pre></details>
          ) },
        ]} />
      )}
      {moreButton}
    </>
  );
}
