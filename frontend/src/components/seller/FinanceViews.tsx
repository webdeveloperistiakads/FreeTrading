"use client";

import { useCallback, useState } from "react";
import { fetchBalance, fetchLedger, fetchMyPlans, fetchPayouts, subscribeToPlan, type EntryType, type Plan } from "@/lib/api/seller";
import { Chip, Table, usePages, when } from "@/components/admin/kit";
import { Button, ButtonLink } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { Link } from "@/lib/view-transitions";
import { SegmentedControl, StatusChip } from "@/components/ui/primitives";
import { useShop } from "./SellerShell";
import { Card, PageHead, useAction, useLoad } from "./parts";

function Figure({ label, value, note, name }: { label: string; value: string; note: string; name: string }) {
  return (
    <div className="rounded-card border border-line bg-surface p-4">
      <div className="text-xs text-muted">{label}</div>
      <div data-balance={name} className="mt-1 text-[1.6rem] font-extrabold">{value}</div>
      <div className="text-xs text-muted">{note}</div>
    </div>
  );
}

export function BalanceView() {
  const { data, placeholder } = useLoad(fetchBalance);
  return (
    <>
      <PageHead title="Balance" text="What Freya owes your shop. Money is paid out every week." action={<ButtonLink href="/seller/ledger" variant="outline">See every entry</ButtonLink>} />
      {placeholder}
      {data && (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <Figure name="total" label="Balance" value={data.total_display} note="Everything, including money still waiting" />
            <Figure name="available" label="Available" value={data.available_display} note="Can be paid out now" />
            <Figure name="pending" label="In the return window" value={data.pending_display} note="Becomes available after the return days" />
          </div>
          {data.available_poisha < 0 && <p role="status" className="rounded-card border border-danger/30 bg-danger-soft p-4 text-sm text-danger">Your balance is below zero, usually after a refund. The next payout happens once new sales cover it.</p>}
          <Card title="When you are paid">
            <p className="text-sm">Every week, if your available balance is at least <b>{data.minimum_payout_display}</b> and one of your <Link href="/seller/payout-accounts" className="au-link">payout accounts</Link> is verified. Payments are sent by hand to that account.</p>
          </Card>
        </>
      )}
    </>
  );
}

const TYPES: Record<string, EntryType | undefined> = { All: undefined, Sales: "sale", Commission: "commission", Delivery: "delivery_fee", Refunds: "refund", Payouts: "payout", Fees: "subscription_fee", Corrections: "adjustment" };

export function LedgerView() {
  const [tab, setTab] = useState("All");
  const load = useCallback((cursor?: string) => fetchLedger(TYPES[tab], cursor), [tab]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Ledger" text="Every amount added to or taken from your balance. Entries are never changed; a mistake is corrected by a new entry." />
      <SegmentedControl label="Filter entries" options={Object.keys(TYPES)} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(e) => e.id} empty="No entries yet. They appear when a parcel is delivered." columns={[
          { head: "When", cell: (e) => <span className="whitespace-nowrap">{when(e.created_at)}</span> },
          { head: "What", cell: (e) => <><b>{e.type.replace(/_/g, " ")}</b><span className="block text-xs text-muted">{e.note}</span></> },
          { head: "Amount", className: "text-right", cell: (e) => <b data-entry={e.type} className={e.amount_poisha < 0 ? "text-danger" : "text-success"}>{e.amount_display}</b> },
          { head: "Balance after", className: "text-right", cell: (e) => e.balance_after_display },
          { head: "Available", cell: (e) => (e.is_available ? <StatusChip tone="success">Yes</StatusChip> : <StatusChip tone="warning">{`From ${when(e.available_at).split(",")[0]}`}</StatusChip>) },
        ]} />
      )}
      {moreButton}
    </>
  );
}

export function PayoutHistoryView() {
  const { items, placeholder, moreButton } = usePages(fetchPayouts);
  return (
    <>
      <PageHead title="Payouts" text="Money sent to you." action={<ButtonLink href="/seller/payout-accounts" variant="outline">Payout accounts</ButtonLink>} />
      {placeholder ?? (
        <Table rows={items} rowKey={(p) => p.id} empty="No payouts yet." columns={[
          { head: "Date", cell: (p) => p.run_date },
          { head: "Amount", cell: (p) => <b>{p.amount_display}</b> },
          { head: "To", cell: (p) => `${p.method} ${p.account_number}` },
          { head: "Status", cell: (p) => <Chip status={p.status} /> },
          { head: "Reference", cell: (p) => p.reference ?? p.failure_reason ?? "–" },
        ]} />
      )}
      {moreButton}
    </>
  );
}

export function PlanView() {
  const { shop } = useShop();
  const { data, reload, placeholder } = useLoad(fetchMyPlans);
  const [choosing, setChoosing] = useState<Plan | null>(null);
  const { busy, run } = useAction();
  const owner = shop.my_role === "owner";
  return (
    <>
      <PageHead title="Plan" text={data ? `You pay ${data.commission_bps / 100}% commission now.` : undefined} />
      {placeholder}
      {data && (data.plans.length === 0 ? <Card title="Plans"><p className="text-sm text-muted">No plans are offered yet.</p></Card> : (
        <div className="grid gap-4 md:grid-cols-3">
          {data.plans.map((p) => {
            const current = data.current_plan_id === p.id;
            return (
              <Card key={p.id} label={p.name}>
                <div className="flex items-center justify-between gap-2"><h2 className="text-[1.25rem]">{p.name}</h2>{current ? <StatusChip tone="success">Your plan</StatusChip> : p.features.badge ? <StatusChip tone="brand">{p.features.badge}</StatusChip> : null}</div>
                <p className="text-[1.5rem] font-extrabold">{p.monthly_fee_poisha ? p.monthly_fee_display : "Free"}<span className="text-sm font-normal text-muted">{p.monthly_fee_poisha ? " / month" : ""}</span></p>
                <p className="text-sm">{p.commission_bps / 100}% commission · {p.product_limit ? `up to ${p.product_limit} products` : "no product limit"}</p>
                <ul className="text-sm text-muted">{p.features.included?.map((line) => <li key={line}>✓ {line}</li>)}</ul>
                {current && data.current_ends_at && <p className="text-xs text-muted">Paid until {when(data.current_ends_at).split(",")[0]}, then renewed.</p>}
                {!current && owner && shop.status === "active" && <Button onClick={() => setChoosing(p)}>Choose {p.name}</Button>}
              </Card>
            );
          })}
        </div>
      ))}
      {data && shop.status !== "active" && <p className="text-sm text-muted">You can choose a plan once your shop is approved.</p>}
      <Modal open={Boolean(choosing)} onOpenChange={(o) => !o && setChoosing(null)} title={`Move to ${choosing?.name}?`}>
        <p className="text-sm text-muted">{choosing?.monthly_fee_poisha ? `${choosing.monthly_fee_display} is taken from your balance now, and again each month.` : "This plan has no monthly fee."} The month you already paid is not refunded.</p>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="outline" onClick={() => setChoosing(null)}>Keep my plan</Button>
          <Button loading={busy === "plan"} onClick={() => void run("plan", async () => { await subscribeToPlan(choosing!.id); await reload(); }, "Plan changed").then(() => setChoosing(null))}>Confirm</Button>
        </div>
      </Modal>
    </>
  );
}
