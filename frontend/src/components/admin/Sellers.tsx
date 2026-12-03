"use client";

import { useCallback, useState } from "react";
import { Link } from "@/lib/view-transitions";
import {
  adjustBalance, approveShop, getShop, listPlans, listShops, reactivateShop, rejectShop, retirePlan, savePlan, setCommission,
  shopBalance, shopLedger, suspendShop, verifyAccount, type Plan, type ShopStatus,
} from "@/lib/api/admin";
import { Button, ButtonLink } from "@/components/ui/button";
import { EmptyState, StatusChip } from "@/components/ui/primitives";
import { useSiteInfo } from "@/components/site-info";
import { commissionPercent } from "@/lib/company";
import { adminLink } from "@/config/admin";
import { Card, PageHead, useAction, useLoad } from "@/components/seller/parts";
import { Chip, Filter, Search, Table, money, optional, text, tk, usePages, useDialog, when, whole, type FieldDef, type FormValues } from "./kit";

const STATUS: Record<string, ShopStatus | undefined> = { All: undefined, "To check": "in_review", "Not sent": "pending_kyc", Active: "active", Rejected: "rejected", Suspended: "suspended" };

export function SellerList() {
  const [tab, setTab] = useState("To check");
  const [q, setQ] = useState("");
  const load = useCallback((cursor?: string) => listShops(STATUS[tab], q, cursor), [tab, q]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Sellers" text="New shops wait under “To check”." />
      <Filter label="Shop status" choices={STATUS} value={tab} onChange={setTab} />
      <Search label="Shop name or phone" onSearch={setQ} />
      {placeholder ?? (
        <Table rows={items} rowKey={(s) => s.slug} empty="No shops here." columns={[
          { head: "Shop", cell: (s) => <Link href={adminLink(`sellers/${s.id}`)} className="font-semibold text-brand">{s.shop_name}</Link> },
          { head: "Phone", cell: (s) => s.phone ?? "–" },
          { head: "District", cell: (s) => s.district ?? "–" },
          { head: "Joined", cell: (s) => when(s.created_at) },
          { head: "Status", cell: (s) => <Chip status={s.status} /> },
        ]} />
      )}
      {moreButton}
    </>
  );
}

const reason: FieldDef[] = [{ name: "reason", label: "Reason (the shop sees this)", type: "textarea", required: true }];

function Money({ id }: { id: string }) {
  const balance = useLoad(useCallback(() => shopBalance(id), [id]));
  const load = useCallback((cursor?: string) => shopLedger(id, cursor), [id]);
  const ledger = usePages(load);
  const { ask, dialog } = useDialog();
  return (
    <Card title="Money">
      {balance.placeholder}
      {balance.data && (
        <dl className="flex flex-wrap gap-6 text-sm">
          <div><dt className="text-muted">Balance</dt><dd data-balance="total" className="text-xl font-extrabold">{balance.data.total_display}</dd></div>
          <div><dt className="text-muted">Available</dt><dd className="text-xl font-extrabold">{balance.data.available_display}</dd></div>
          <div><dt className="text-muted">In return window</dt><dd className="text-xl font-extrabold">{balance.data.pending_display}</dd></div>
        </dl>
      )}
      <Button variant="outline" size="sm" onClick={() => ask({
        title: "Correct the balance",
        text: "This adds a new entry. Entries are never edited. Use a minus sign to take money away.",
        submit: "Add entry",
        fields: [{ name: "amount", label: "Amount (Tk)", type: "money", required: true }, { name: "note", label: "Why", type: "textarea", required: true }],
        onSubmit: async (v) => { await adjustBalance(id, money(v, "amount"), text(v, "note")); await Promise.all([balance.reload(), ledger.reload()]); },
      })}>Add a correction</Button>
      {ledger.placeholder ?? (
        <Table rows={ledger.items} rowKey={(e) => e.id} empty="No entries yet." columns={[
          { head: "When", cell: (e) => when(e.created_at) },
          { head: "Type", cell: (e) => e.type.replace(/_/g, " ") },
          { head: "Note", cell: (e) => e.note ?? "–" },
          { head: "Amount", cell: (e) => <b>{e.amount_display}</b>, className: "text-right" },
          { head: "Balance", cell: (e) => e.balance_after_display, className: "text-right" },
        ]} />
      )}
      {ledger.moreButton}
      {dialog}
    </Card>
  );
}

export function SellerDetail({ id }: { id: string }) {
  const { data: shop, setData, placeholder } = useLoad(useCallback(() => getShop(id), [id]));
  const { busy, run } = useAction();
  const { ask, dialog } = useDialog();
  const { plans_enabled: plansOn } = useSiteInfo();
  if (!shop) return <><PageHead title="Shop" />{placeholder}</>;
  const kyc = shop.kyc;
  const decide = (title: string, call: (why: string) => Promise<typeof shop>) =>
    ask({ title, submit: title, fields: reason, onSubmit: async (v) => setData(await call(text(v, "reason"))) });
  return (
    <>
      <PageHead title={shop.shop_name} text={`/${shop.slug} · joined ${when(shop.created_at)}`} action={<Chip status={shop.status} />} />
      <div className="flex flex-wrap gap-3">
        {shop.status === "in_review" && <Button loading={busy === "approve"} disabled={busy !== null} onClick={() => void run("approve", async () => setData(await approveShop(id)), "Shop approved")}>Approve shop</Button>}
        {shop.status === "in_review" && <Button variant="outline" onClick={() => decide("Reject shop", (why) => rejectShop(id, why))}>Reject</Button>}
        {shop.status === "active" && <Button variant="outline" onClick={() => decide("Suspend shop", (why) => suspendShop(id, why))}>Suspend</Button>}
        {shop.status === "suspended" && <Button loading={busy === "re"} onClick={() => void run("re", async () => setData(await reactivateShop(id)), "Shop is open again")}>Reactivate</Button>}
        <ButtonLink href={adminLink("sellers")} variant="ghost">Back to sellers</ButtonLink>
      </div>
      {shop.rejection_reason && <p role="status" className="rounded-card border border-danger/30 bg-danger-soft p-4 text-sm text-danger">{shop.rejection_reason}</p>}
      <div className="grid gap-6 lg:grid-cols-2 [&>*]:min-w-0">
        <Card title="Shop">
          <p className="text-sm">{shop.description || "No description."}</p>
          <p className="text-sm">Owner: <b>{shop.owner_name ?? "–"}</b> {shop.owner_phone}<br />Shop phone: {shop.phone ?? "–"}<br />Email: {shop.email ?? "–"}</p>
          <p className="text-sm">Pickup: {shop.pickup_address ? `${shop.pickup_name}, ${shop.pickup_phone}, ${shop.pickup_address}, ${shop.pickup_area}, ${shop.pickup_district}` : "not given"}</p>
        </Card>
        <Card title="Documents">
          {!kyc ? <p className="text-sm text-muted">Nothing sent yet.</p> : (
            <>
              <p className="text-sm">NID: <b>{kyc.nid_number ?? "–"}</b><br />Trade licence: <b>{kyc.trade_licence_number ?? "–"}</b><br />TIN: {kyc.tin ?? "–"}</p>
              <ul className="flex flex-wrap gap-2">
                {([["NID front", kyc.nid_front_url], ["NID back", kyc.nid_back_url], ["Trade licence", kyc.trade_licence_url]] as const).map(([label, url]) => (
                  <li key={label}>{url ? <a href={url} className="au-link text-sm" rel="noreferrer">{label}</a> : <span className="text-sm text-muted">{label}: missing</span>}</li>
                ))}
              </ul>
              <p className="text-xs text-muted">The file links work for 5 minutes. Reload the page for new ones.</p>
            </>
          )}
        </Card>
      </div>
      <Card title="Payout accounts">
        <Table rows={shop.payout_accounts} rowKey={(a) => a.id} empty="No account added." columns={[
          { head: "Type", cell: (a) => a.type },
          { head: "Holder", cell: (a) => a.account_name },
          { head: "Number", cell: (a) => <>{a.account_number}{a.bank_name && <span className="block text-xs text-muted">{a.bank_name}, {a.branch} {a.routing_number}</span>}</> },
          { head: "Checked", cell: (a) => a.verified ? <StatusChip tone="success">Verified</StatusChip> : <Button size="sm" variant="outline" loading={busy === a.id} onClick={() => void run(a.id, async () => setData(await verifyAccount(id, a.id)), "Account verified")}>Mark verified</Button> },
        ]} />
        <p className="text-xs text-muted">Payouts go only to verified accounts.</p>
      </Card>
      <Card title="Commission">
        <p className="text-sm">This shop pays <b>{shop.effective_commission_bps / 100}%</b> ({!plansOn ? "the same for every shop: plans are off" : shop.commission_bps !== null ? "its own rate" : shop.plan_name ? `from the ${shop.plan_name} plan` : "the default rate"}).</p>
        {!plansOn && (shop.commission_bps !== null || shop.plan_name) && (
          <p className="text-xs text-muted">Kept but not used:{shop.commission_bps !== null && ` own rate ${shop.commission_bps / 100}%`}{shop.plan_name && ` · ${shop.plan_name} plan`}.</p>
        )}
        {plansOn && <Button variant="outline" size="sm" onClick={() => ask({
          title: "Change commission",
          text: "Leave empty to follow the plan or the default. Orders already placed keep their rate.",
          submit: "Save rate",
          fields: [{ name: "percent", label: "Percent", type: "number", value: shop.commission_bps !== null ? String(shop.commission_bps / 100) : "" }],
          onSubmit: async (v) => {
            const raw = text(v, "percent");
            const bps = raw === "" ? null : Math.round(Number(raw) * 100);
            if (bps !== null && !Number.isFinite(bps)) throw new Error("Enter a number");
            setData(await setCommission(id, bps));
          },
        })}>Change rate</Button>}
      </Card>
      <Money id={id} />
      {dialog}
    </>
  );
}

const planFields = (p?: Plan): FieldDef[] => [
  { name: "name", label: "Name", required: true, value: p?.name },
  { name: "fee", label: "Monthly fee (Tk)", type: "money", required: true, value: p ? String(p.monthly_fee_poisha / 100) : "0" },
  { name: "commission", label: "Commission (%)", type: "number", required: true, value: p ? String(p.commission_bps / 100) : "10" },
  { name: "limit", label: "Product limit", type: "number", hint: "Empty: no limit", value: p?.product_limit ? String(p.product_limit) : "" },
  { name: "tagline", label: "Tagline", value: p?.features?.tagline },
  { name: "badge", label: "Badge", value: p?.features?.badge },
  { name: "included", label: "Included (one per line)", type: "textarea", value: p?.features?.included?.join("\n") },
  { name: "excluded", label: "Not included (one per line)", type: "textarea", value: p?.features?.excluded?.join("\n") },
  { name: "sort_order", label: "Order", type: "number", required: true, value: String(p?.sort_order ?? 0) },
  { name: "is_active", label: "Offered to shops", type: "checkbox", value: p?.is_active ?? true },
];
const lines = (v: FormValues, name: string) => text(v, name).split("\n").map((l) => l.trim()).filter(Boolean);
const planBody = (v: FormValues) => ({
  name: text(v, "name"),
  monthly_fee_poisha: money(v, "fee"),
  commission_bps: Math.round(Number(text(v, "commission")) * 100),
  product_limit: optional(v, "limit") === null ? null : whole(v, "limit"),
  features: { tagline: text(v, "tagline"), badge: text(v, "badge"), included: lines(v, "included"), excluded: lines(v, "excluded") },
  sort_order: whole(v, "sort_order"),
  is_active: Boolean(v.is_active),
});

export function Plans() {
  const info = useSiteInfo();
  if (info.plans_enabled) return <PlanTable />;
  return (
    <>
      <PageHead title="Plans" />
      <EmptyState title="Plans are off" body={`Every shop pays the same ${commissionPercent(info)}% commission and there is no monthly fee. Plans and shop rates that are stored are kept, not used.`} />
    </>
  );
}

function PlanTable() {
  const { data, reload, placeholder } = useLoad(listPlans);
  const { ask, dialog } = useDialog();
  const edit = (p?: Plan) => ask({ title: p ? `Change ${p.name}` : "Add a plan", submit: "Save plan", fields: planFields(p), onSubmit: async (v) => { await savePlan(planBody(v), p?.id); await reload(); } });
  return (
    <>
      <PageHead title="Plans" text="What shops can subscribe to. The fee is charged to the shop's balance each month." action={<Button onClick={() => edit()}>Add a plan</Button>} />
      {placeholder}
      {data && (
        <Table rows={data} rowKey={(p) => p.name} empty="No plans yet." columns={[
          { head: "Plan", cell: (p) => <b>{p.name}</b> },
          { head: "Monthly fee", cell: (p) => tk(p.monthly_fee_poisha) },
          { head: "Commission", cell: (p) => `${p.commission_bps / 100}%` },
          { head: "Products", cell: (p) => p.product_limit ?? "No limit" },
          { head: "Status", cell: (p) => <Chip status={p.is_active ? "active" : "off"} /> },
          { head: "", cell: (p) => (
            <div className="flex justify-end gap-2">
              <Button size="sm" variant="outline" onClick={() => edit(p)}>Change</Button>
              {p.is_active && <Button size="sm" variant="ghost" onClick={() => ask({ title: `Switch off ${p.name}?`, text: "Shops on it keep their paid month. It is not renewed.", submit: "Switch off", onSubmit: async () => { await retirePlan(p.id); await reload(); } })}>Switch off</Button>}
            </div>
          ) },
        ]} />
      )}
      {dialog}
    </>
  );
}
