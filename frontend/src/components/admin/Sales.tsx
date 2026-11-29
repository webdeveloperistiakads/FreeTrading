"use client";

import { useCallback, useState } from "react";
import { Link } from "@/lib/view-transitions";
import {
  blockUser, cancelOrder, cancelRefund, createRefund, getOrder, getUser, listOrders, listPayouts, listRefunds, listUsers, moveParcel,
  payoutFailed, payoutPaid, payoutProcessing, processRefund, resetSessions, runPayouts, setRoles, unblockUser,
  type AssignableRole, type OrderRow, type ParcelStatus, type Payout, type Refund,
} from "@/lib/api/admin";
import { Button, ButtonLink } from "@/components/ui/button";
import { adminLink } from "@/config/admin";
import { Card, PageHead, useAction, useLoad } from "@/components/seller/parts";
import { useAuth } from "@/lib/auth/AuthProvider";
import { Chip, Filter, Search, Table, money, text, tk, usePages, useDialog, when, whole, type FieldDef } from "./kit";
import { useStaff } from "./AdminShell";

const why = (label = "Reason"): FieldDef[] => [{ name: "reason", label, type: "textarea", required: true }];
const ref: FieldDef[] = [{ name: "reference", label: "bKash, Nagad or bank reference", required: true }];

/* ---------------------------------------------------------------- orders */
const ORDER_TABS: Record<string, OrderRow["status"] | undefined> = { All: undefined, Pending: "pending", Processing: "processing", Shipped: "shipped", Delivered: "delivered", Cancelled: "cancelled" };

export function OrderList() {
  const [tab, setTab] = useState("All");
  const [q, setQ] = useState("");
  const load = useCallback((cursor?: string) => listOrders(ORDER_TABS[tab], q, cursor), [tab, q]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Orders" />
      <Search label="Order number or phone" onSearch={setQ} />
      <Filter label="Order status" choices={ORDER_TABS} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(o) => o.number} empty="No orders found." columns={[
          { head: "Order", cell: (o) => <Link href={adminLink(`orders/${o.number}`)} className="font-semibold text-brand">{o.number}</Link> },
          { head: "Customer", cell: (o) => <>{o.customer_name}<span className="block text-xs text-muted">{o.customer_phone}</span></> },
          { head: "Placed", cell: (o) => when(o.placed_at) },
          { head: "Parcels", cell: (o) => o.parcel_count },
          { head: "Total", cell: (o) => <b>{o.total_display}</b> },
          { head: "Status", cell: (o) => <div className="flex flex-wrap gap-1"><Chip status={o.status} /><Chip status={o.payment_status} /></div> },
        ]} />
      )}
      {moreButton}
    </>
  );
}

export function OrderDetailView({ number }: { number: string }) {
  const { data, setData, reload, placeholder } = useLoad(useCallback(() => getOrder(number), [number]));
  const { ask, dialog } = useDialog();
  const { isAdmin } = useStaff();
  if (!data) return <><PageHead title={number} />{placeholder}</>;
  const o = data.order;
  return (
    <>
      <PageHead title={o.number} text={`Placed ${when(o.placed_at)}`} action={<Chip status={o.status} />} />
      <div className="grid gap-6 lg:grid-cols-2 [&>*]:min-w-0">
        <Card title="Customer">
          <p className="text-sm"><b>{o.address.name}</b><br />{o.address.phone}<br />{o.address.line}<br />{o.address.area}, {o.address.district}</p>
          <ButtonLink href={adminLink(`users/${data.customer_id}`)} variant="outline" size="sm">Open account</ButtonLink>
        </Card>
        <Card title="Money">
          <dl className="space-y-1 text-sm">
            <div className="flex justify-between"><dt className="text-muted">Goods</dt><dd>{o.subtotal_display}</dd></div>
            <div className="flex justify-between"><dt className="text-muted">Voucher</dt><dd>{o.discount_display}</dd></div>
            <div className="flex justify-between"><dt className="text-muted">Delivery</dt><dd>{o.delivery_fee_display}</dd></div>
            <div className="flex justify-between font-bold"><dt>Total</dt><dd>{o.total_display}</dd></div>
            <div className="flex justify-between"><dt className="text-muted">{o.payment && o.payment.method !== "cod" ? o.payment.method : "Cash"}</dt><dd>{o.payment?.status} · {o.payment?.amount_display}</dd></div>
          </dl>
        </Card>
      </div>
      {data.parcels.map((p) => (
        <Card key={p.number} title={`${p.number} · ${p.shop_name}`} label={`Parcel ${p.number}`}>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <Chip status={p.status} />
            <span>Rider collects <b>{p.cod_amount_display}</b></span>
            <span className="text-muted">Commission {tk(p.commission_poisha)}</span>
            {p.tracking_code && <span className="text-muted">{p.courier_name} {p.tracking_code}</span>}
            {p.cash_collected_at && (!o.payment || o.payment.method === "cod") && <span className="text-success">Cash collected {tk(p.cash_collected_poisha)} on {when(p.cash_collected_at)}</span>}
          </div>
          <Table rows={p.items} rowKey={(i) => i.id} columns={[
            { head: "Item", cell: (i) => <>{i.name}<span className="block text-xs text-muted">{i.variant_name}</span></> },
            { head: "Qty", cell: (i) => i.qty },
            { head: "Paid for goods", cell: (i) => tk(i.paid_poisha) },
            { head: "", className: "text-right", cell: (i) => isAdmin && p.status === "delivered" && (
              <Button size="sm" variant="outline" onClick={() => ask({
                title: `Refund ${i.name}`,
                text: `At most ${tk(i.paid_poisha)} for ${i.qty} unit(s). The delivery fee is not refunded. You pay the customer by hand afterwards.`,
                submit: "Create refund",
                fields: [
                  { name: "qty", label: "Units", type: "number", required: true, value: "1" },
                  { name: "amount", label: "Amount (Tk)", type: "money", required: true, value: String(Math.floor(i.paid_poisha / i.qty) / 100) },
                  { name: "method", label: "How you will pay", type: "select", value: "bkash", options: [{ value: "bkash", label: "bKash" }, { value: "nagad", label: "Nagad" }, { value: "bank", label: "Bank" }, { value: "cash", label: "Cash" }] },
                  ...why(),
                  { name: "returned", label: "The item came back to us", type: "checkbox" },
                ],
                onSubmit: async (v) => {
                  await createRefund({ seller_order_number: p.number, order_item_id: i.id, qty: whole(v, "qty"), amount_poisha: money(v, "amount"), method: text(v, "method") as "bkash", reason: text(v, "reason"), item_returned: Boolean(v.returned) });
                  await reload();
                },
              })}>Refund</Button>
            ) },
          ]} />
          {isAdmin && (
            <div className="flex flex-wrap gap-2">
              {p.next_statuses.map((s) => (
                <Button key={s} size="sm" onClick={() => ask({ title: `Move to ${s.replace(/_/g, " ")}?`, submit: "Move parcel", fields: why("Why you are moving it"), onSubmit: async (v) => { await moveParcel(p.number, s as ParcelStatus, text(v, "reason")); await reload(); } })}>Mark {s.replace(/_/g, " ")}</Button>
              ))}
              {p.can_cancel && <Button size="sm" variant="ghost" onClick={() => ask({ title: `Cancel ${p.number}?`, submit: "Cancel parcel", fields: why(), onSubmit: async (v) => setData(await cancelOrder(o.number, text(v, "reason"), p.number)) })}>Cancel parcel</Button>}
            </div>
          )}
        </Card>
      ))}
      <ButtonLink href={adminLink("orders")} variant="ghost">Back to orders</ButtonLink>
      {dialog}
    </>
  );
}

/* ---------------------------------------------------------------- refunds */
const REFUND_TABS: Record<string, Refund["status"] | undefined> = { "To pay": "pending", Processed: "processed", Cancelled: "cancelled", All: undefined };

export function Refunds() {
  const [tab, setTab] = useState("To pay");
  const load = useCallback((cursor?: string) => listRefunds(REFUND_TABS[tab], cursor), [tab]);
  const { items, placeholder, moreButton, reload } = usePages(load);
  const { ask, dialog } = useDialog();
  const { isAdmin } = useStaff();
  return (
    <>
      <PageHead title="Refunds" text="Create a refund from a delivered order. Cash orders: pay the customer by hand, then mark it processed. Online orders: send it from here. The shop's balance is charged." />
      <Filter label="Refund status" choices={REFUND_TABS} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(r) => r.id} empty="No refunds here." columns={[
          { head: "Order", cell: (r) => <Link href={adminLink(`orders/${r.order_number}`)} className="font-semibold text-brand">{r.seller_order_number}</Link> },
          { head: "Item", cell: (r) => <>{r.item_name} × {r.qty}<span className="block text-xs text-muted">{r.reason}</span></> },
          { head: "Amount", cell: (r) => <><b>{r.amount_display}</b><span className="block text-xs text-muted">{r.method}{r.reference && ` · ${r.reference}`}</span></> },
          { head: "Status", cell: (r) => <Chip status={r.status} /> },
          { head: "", cell: (r) => isAdmin && r.status === "pending" && (
            <div className="flex justify-end gap-2">
              <Button size="sm" onClick={() => ask(r.paid_online
                ? { title: `Send ${r.amount_display} back?`, text: "Paid online: the payment company sends it to the customer. This cannot be undone.", submit: "Send refund", onSubmit: async () => { await processRefund(r.id, null); await reload(); } }
                : { title: `Mark ${r.amount_display} as paid back?`, submit: "Mark processed", fields: ref, onSubmit: async (v) => { await processRefund(r.id, text(v, "reference")); await reload(); } })}>{r.paid_online ? "Send refund" : "Processed"}</Button>
              <Button size="sm" variant="ghost" onClick={() => ask({ title: "Cancel this refund?", submit: "Cancel refund", fields: why(), onSubmit: async (v) => { await cancelRefund(r.id, text(v, "reason")); await reload(); } })}>Cancel</Button>
            </div>
          ) },
        ]} />
      )}
      {moreButton}
      {dialog}
    </>
  );
}

/* ---------------------------------------------------------------- payouts */
const PAYOUT_TABS: Record<string, Payout["status"] | undefined> = { Pending: "pending", Processing: "processing", Paid: "paid", Failed: "failed", All: undefined };

export function Payouts() {
  const [tab, setTab] = useState("Pending");
  const load = useCallback((cursor?: string) => listPayouts(PAYOUT_TABS[tab], cursor), [tab]);
  const { items, placeholder, moreButton, reload } = usePages(load);
  const { ask, dialog } = useDialog();
  const { busy, run } = useAction();
  const [last, setLast] = useState("");
  return (
    <>
      <PageHead title="Payouts" text="Made every week for shops that are owed at least the minimum and have a verified account. You pay by hand."
        action={<Button loading={busy === "run"} onClick={() => void run("run", async () => { const r = await runPayouts(); setLast(`${r.created} payout${r.created === 1 ? "" : "s"} created, ${r.total_display}`); await reload(); })}>Make payouts now</Button>} />
      {last && <p role="status" data-run className="rounded-card border border-line bg-surface p-3 text-sm">{last}</p>}
      <Filter label="Payout status" choices={PAYOUT_TABS} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(p) => p.id} empty="No payouts here." columns={[
          { head: "Shop", cell: (p) => <Link href={adminLink(`sellers/${p.seller_id}`)} className="font-semibold text-brand">{p.shop_name}</Link> },
          { head: "Amount", cell: (p) => <b>{p.amount_display}</b> },
          { head: "Pay to", cell: (p) => <>{p.method} {p.account_number}<span className="block text-xs text-muted">{p.account_name}{p.bank_name && ` · ${p.bank_name}, ${p.branch}`}</span></> },
          { head: "Run", cell: (p) => p.run_date },
          { head: "Status", cell: (p) => <><Chip status={p.status} /><span className="block text-xs text-muted">{p.reference ?? p.failure_reason}</span></> },
          { head: "", cell: (p) => (p.status === "pending" || p.status === "processing") && (
            <div className="flex flex-wrap justify-end gap-2">
              {p.status === "pending" && <Button size="sm" variant="outline" loading={busy === p.id} onClick={() => void run(p.id, async () => { await payoutProcessing(p.id); await reload(); }, "Marked as processing")}>Processing</Button>}
              <Button size="sm" onClick={() => ask({ title: `Mark ${p.amount_display} as paid?`, text: `To ${p.method} ${p.account_number}.`, submit: "Mark paid", fields: ref, onSubmit: async (v) => { await payoutPaid(p.id, text(v, "reference")); await reload(); } })}>Paid</Button>
              <Button size="sm" variant="ghost" onClick={() => ask({ title: "Payment failed?", text: "The money goes back to the shop's balance.", submit: "Mark failed", fields: why("What went wrong"), onSubmit: async (v) => { await payoutFailed(p.id, text(v, "reason")); await reload(); } })}>Failed</Button>
            </div>
          ) },
        ]} />
      )}
      {moreButton}
      {dialog}
    </>
  );
}

/* ---------------------------------------------------------------- users */
export function UserList() {
  const [q, setQ] = useState("");
  const load = useCallback((cursor?: string) => listUsers(q, cursor), [q]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Users" />
      <Search label="Name, email or phone" onSearch={setQ} />
      {placeholder ?? (
        <Table rows={items} rowKey={(u) => u.id} empty="Nobody found." columns={[
          { head: "Name", cell: (u) => <Link href={adminLink(`users/${u.id}`)} className="font-semibold text-brand">{u.name}</Link> },
          { head: "Phone", cell: (u) => u.phone ?? "–" },
          { head: "Email", cell: (u) => u.email ?? "–" },
          { head: "Roles", cell: (u) => u.roles.join(", ").replace(/_/g, " ") },
          { head: "Joined", cell: (u) => when(u.created_at) },
          { head: "Status", cell: (u) => <Chip status={u.status} /> },
        ]} />
      )}
      {moreButton}
    </>
  );
}

const ROLES: AssignableRole[] = ["customer", "support", "admin", "pharmacist"];

export function UserDetailView({ id }: { id: string }) {
  const { data: u, setData, placeholder } = useLoad(useCallback(() => getUser(id), [id]));
  const { ask, dialog } = useDialog();
  const { isAdmin } = useStaff();
  const me = useAuth().user;
  if (!u) return <><PageHead title="User" />{placeholder}</>;
  const own = me?.id === u.id;
  return (
    <>
      <PageHead title={u.name} text={`${u.phone ?? "No phone"} · ${u.email ?? "no email"}`} action={<Chip status={u.status} />} />
      <Card title="Account">
        <p className="text-sm">Roles: <b>{u.roles.join(", ").replace(/_/g, " ")}</b><br />Phone checked: {u.phone_verified ? "yes" : "no"}<br />Signed in on {u.active_sessions} device(s)<br />Last sign in: {when(u.last_login_at)}</p>
        {isAdmin && !own && (
          <div className="flex flex-wrap gap-2">
            {u.status === "active"
              ? <Button size="sm" variant="outline" onClick={() => ask({ title: `Block ${u.name}?`, text: "They are signed out everywhere and cannot sign in.", submit: "Block", onSubmit: async () => setData(await blockUser(id)) })}>Block</Button>
              : <Button size="sm" onClick={() => ask({ title: `Unblock ${u.name}?`, submit: "Unblock", onSubmit: async () => setData(await unblockUser(id)) })}>Unblock</Button>}
            <Button size="sm" variant="outline" onClick={() => ask({ title: "Sign out everywhere?", submit: "Sign out all devices", onSubmit: async () => setData(await resetSessions(id)) })}>Reset sessions</Button>
            <Button size="sm" variant="outline" onClick={() => ask({
              title: "Change roles",
              text: "Seller roles follow shop membership and are not changed here.",
              submit: "Save roles",
              fields: ROLES.map((r) => ({ name: r, label: r, type: "checkbox", value: u.roles.includes(r) })),
              onSubmit: async (v) => setData(await setRoles(id, ROLES.filter((r) => v[r]))),
            })}>Change roles</Button>
          </div>
        )}
        {own && <p className="text-sm text-muted">This is your own account. Another admin has to change it.</p>}
      </Card>
      <ButtonLink href={adminLink("users")} variant="ghost">Back to users</ButtonLink>
      {dialog}
    </>
  );
}
