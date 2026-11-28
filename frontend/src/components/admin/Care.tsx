"use client";

/** Staff screens of Phase 7: prescriptions, late returns, review moderation and support tickets. */
import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Select, TextArea } from "@/components/forms";
import { PageHead, useAction, useLoad } from "@/components/seller/parts";
import { ReturnPanel } from "@/components/returns/ReturnPanel";
import { Thread } from "@/components/support/Thread";
import { adminLink } from "@/config/admin";
import { fetchStaffReviews, hideReview, showReview } from "@/lib/api/engagement";
import { approvePrescription, fetchQueue, fetchStaffPrescription, rejectPrescription, type PrescriptionStatus } from "@/lib/api/pharmacy";
import { approveAdminReturn, fetchAdminReturn, fetchAdminReturns, receiveAdminReturn, REASONS, rejectAdminReturn } from "@/lib/api/returns";
import { assignTicket, fetchStaffTicket, fetchStaffTickets, fetchTicketStaff, setTicketStatus, staffReply, type TicketStatus } from "@/lib/api/support";
import { Link } from "@/lib/view-transitions";
import { useStaff } from "./AdminShell";
import { Chip, Filter, Search, Table, text, optional, useDialog, usePages, when } from "./kit";

const back = (page: string, label: string) => <Link href={adminLink(page)} className="text-sm font-semibold text-brand">← {label}</Link>;
const why = (label: string) => [{ name: "reason", label, type: "textarea" as const, required: true }];

/* ---------------------------------------------------------------- prescriptions */
const RX_TABS: Record<string, PrescriptionStatus | undefined> = { Waiting: "pending", Approved: "approved", Rejected: "rejected", Expired: "expired" };

export function Prescriptions() {
  const [tab, setTab] = useState("Waiting");
  const load = useCallback((cursor?: string) => fetchQueue(RX_TABS[tab]!, cursor), [tab]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Prescriptions" text="The longest waiting is first. Opening a prescription is written to the audit log." />
      <Filter label="Prescription status" choices={RX_TABS} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(r) => r.id} empty="No prescriptions here." columns={[
          { head: "Patient", cell: (r) => <Link href={adminLink(`prescriptions/${r.id}`)} className="font-semibold text-brand">{r.patient_name}</Link> },
          { head: "Customer", cell: (r) => <>{r.customer_name}<span className="block text-xs text-muted">{r.customer_phone}</span></> },
          { head: "Pages", cell: (r) => r.pages },
          { head: "Sent", cell: (r) => when(r.created_at) },
          { head: "Status", cell: (r) => <Chip status={r.status} /> },
        ]} />
      )}
      {moreButton}
    </>
  );
}

const inMonths = (n: number) => {
  const d = new Date();
  d.setMonth(d.getMonth() + n);
  return d.toISOString().slice(0, 10);
};

export function PrescriptionReview({ id }: { id: string }) {
  const load = useCallback(() => fetchStaffPrescription(id), [id]);
  const { data, placeholder, reload } = useLoad(load);
  const { ask, dialog } = useDialog();
  if (!data) return placeholder;
  return (
    <>
      {back("prescriptions", "All prescriptions")}
      <PageHead title={`Prescription of ${data.patient_name}`} text={`${data.customer_name} · ${data.customer_phone ?? "no phone"} · sent ${when(data.created_at)}`} />
      <p className="flex flex-wrap items-center gap-3 text-sm"><Chip status={data.status} />{data.expires_on && <span>Valid until {data.expires_on}</span>}{data.rejection_reason && <span>Reason: {data.rejection_reason}</span>}</p>
      {data.notes && <p className="rounded-card border border-line bg-surface p-4 text-sm"><b>Customer&apos;s note:</b> {data.notes}</p>}
      <ul className="flex flex-wrap gap-4" aria-label="Pages">
        {data.file_urls.map((url, i) => (
          <li key={url} className="space-y-1">
            <a href={url} target="_blank" rel="noopener noreferrer" className="block text-sm font-semibold text-brand underline">Open page {i + 1}</a>
            {!url.includes(".pdf") && (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={url} alt={`Prescription page ${i + 1}`} className="max-h-96 max-w-full rounded-card border border-line" />
            )}
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted">The links work for 5 minutes. Reload the page for new ones.</p>
      {data.status === "pending" && (
        <div className="flex gap-3">
          <Button onClick={() => ask({
            title: "Approve this prescription?", text: "The customer gets an SMS and can order prescription medicine until the end date.", submit: "Approve",
            fields: [
              { name: "expires_on", label: "Valid until", type: "date", required: true, value: inMonths(6) },
              { name: "doctor_name", label: "Doctor's name" },
              { name: "issued_on", label: "Written on", type: "date" },
            ],
            onSubmit: async (v) => { await approvePrescription(id, { expires_on: text(v, "expires_on"), doctor_name: optional(v, "doctor_name"), issued_on: optional(v, "issued_on") }); await reload(); },
          })}>Approve</Button>
          <Button variant="outline" onClick={() => ask({ title: "Reject this prescription?", text: "The customer gets this reason by SMS.", submit: "Reject", fields: why("Reason"), onSubmit: async (v) => { await rejectPrescription(id, text(v, "reason")); await reload(); } })}>Reject</Button>
        </div>
      )}
      {dialog}
    </>
  );
}

/* ---------------------------------------------------------------- returns */
export function AdminReturns() {
  const [tab, setTab] = useState("Waiting for Freya");
  const load = useCallback((cursor?: string) => fetchAdminReturns(tab === "Waiting for Freya" ? { overdue: true, cursor } : { cursor }), [tab]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Returns" text="The shop has 48 hours to decide. After that Freya decides here." />
      <Filter label="Returns shown" choices={{ "Waiting for Freya": "overdue", All: "all" }} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(r) => r.number} empty="No returns here." columns={[
          { head: "Return", cell: (r) => <Link href={adminLink(`returns/${r.number}`)} className="font-semibold text-brand">{r.number}</Link> },
          { head: "Order", cell: (r) => <>{r.seller_order_number}<span className="block text-xs text-muted">{r.shop_name}</span></> },
          { head: "Why", cell: (r) => REASONS[r.reason] },
          { head: "Asked", cell: (r) => when(r.created_at) },
          { head: "Status", cell: (r) => <Chip status={r.status} /> },
        ]} />
      )}
      {moreButton}
    </>
  );
}

export function AdminReturn({ id }: { id: string }) {
  const load = useCallback(() => fetchAdminReturn(id), [id]);
  const { data, placeholder, reload } = useLoad(load);
  if (!data) return placeholder;
  return (
    <>
      {back("returns", "All returns")}
      <ReturnPanel data={data} onChange={reload} actions={{ approve: approveAdminReturn, reject: rejectAdminReturn, receive: receiveAdminReturn }} />
    </>
  );
}

/* ---------------------------------------------------------------- reviews */
const REVIEW_TABS: Record<string, string> = { Shown: "shown", Hidden: "hidden" };

export function Reviews() {
  const [tab, setTab] = useState("Shown");
  const load = useCallback((cursor?: string) => fetchStaffReviews(tab === "Hidden", cursor), [tab]);
  const { items, placeholder, moreButton, reload } = usePages(load);
  const { ask, dialog } = useDialog();
  const { busy, run } = useAction();
  const { isAdmin } = useStaff();
  return (
    <>
      <PageHead title="Reviews" text="Hiding a review removes it from the shop and from the stars. It is never deleted." />
      <Filter label="Review visibility" choices={REVIEW_TABS} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(r) => r.id} empty="No reviews here." columns={[
          { head: "Product", cell: (r) => <><Link href={`/p/${r.product_slug}`} className="font-semibold text-brand">{r.product_name}</Link><span className="block text-xs text-muted">{r.shop_name}</span></> },
          { head: "Review", cell: (r) => <><b>{r.rating} of 5{r.title && ` · ${r.title}`}</b><span className="block max-w-md text-sm">{r.body}</span><span className="block text-xs text-muted">{r.author} · {when(r.created_at)}{r.hidden_reason && ` · hidden: ${r.hidden_reason}`}</span></> },
          { head: "", cell: (r) => isAdmin && (r.hidden
            ? <Button size="sm" variant="outline" loading={busy === r.id} onClick={() => void run(r.id, async () => { await showReview(r.id); await reload(); }, "The review is shown again")}>Show</Button>
            : <Button size="sm" variant="outline" onClick={() => ask({ title: "Hide this review?", submit: "Hide review", fields: why("Why is it hidden?"), onSubmit: async (v) => { await hideReview(r.id, text(v, "reason")); await reload(); } })}>Hide</Button>) },
        ]} />
      )}
      {moreButton}
      {dialog}
    </>
  );
}

/* ---------------------------------------------------------------- support tickets */
const TICKET_TABS: Record<string, TicketStatus | undefined> = { Open: "open", "Waiting for customer": "waiting_customer", Resolved: "resolved", Closed: "closed", All: undefined };
const STATUS_LABEL: Record<TicketStatus, string> = { open: "Open", waiting_customer: "Waiting for customer", resolved: "Resolved", closed: "Closed" };

export function Tickets() {
  const [tab, setTab] = useState("Open");
  const [q, setQ] = useState("");
  const load = useCallback((cursor?: string) => fetchStaffTickets({ status: TICKET_TABS[tab], q: q || undefined, cursor }), [tab, q]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Support tickets" />
      <Search label="Ticket, phone, name or order" onSearch={setQ} />
      <Filter label="Ticket status" choices={TICKET_TABS} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(t) => t.number} empty="No tickets here." columns={[
          { head: "Ticket", cell: (t) => <Link href={adminLink(`tickets/${t.number}`)} className="font-semibold text-brand">{t.number}</Link> },
          { head: "From", cell: (t) => <>{t.name}<span className="block text-xs text-muted">{t.phone}</span></> },
          { head: "Topic", cell: (t) => <>{t.topic}<span className="block text-xs text-muted">{t.order_number}</span></> },
          { head: "Assigned", cell: (t) => t.assigned_name ?? "Nobody" },
          { head: "Sent", cell: (t) => when(t.created_at) },
          { head: "Status", cell: (t) => <Chip status={t.status} /> },
        ]} />
      )}
      {moreButton}
    </>
  );
}

export function TicketDesk({ id }: { id: string }) {
  const load = useCallback(() => fetchStaffTicket(id), [id]);
  const { data, placeholder, reload } = useLoad(load);
  const [staff, setStaff] = useState<{ id: string; name: string }[]>([]);
  const [reply, setReply] = useState("");
  const { busy, run } = useAction();
  useEffect(() => { void fetchTicketStaff().then(setStaff, () => undefined); }, []);
  if (!data) return placeholder;
  const t = data.ticket;
  const how = t.reply_by === "email" && t.email ? `email to ${t.email}` : `SMS to ${t.phone}`;
  return (
    <>
      {back("tickets", "All tickets")}
      <PageHead title={`${t.number} · ${t.topic}`} text={`${t.name} · ${t.phone}${t.email ? ` · ${t.email}` : ""}${t.order_number ? ` · order ${t.order_number}` : ""} · wants a ${t.reply_by === "call" ? "call" : `reply by ${t.reply_by}`}`} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Select label="Status" value={t.status} onValueChange={(v) => void run("status", async () => { await setTicketStatus(id, v as TicketStatus); await reload(); }, "Status changed")} options={Object.entries(STATUS_LABEL).map(([value, label]) => ({ value, label }))} />
        <Select label="Assigned to" value={t.assigned_to ?? "none"} onValueChange={(v) => void run("assign", async () => { await assignTicket(id, v === "none" ? null : v); await reload(); }, "Assignment saved")} options={[{ value: "none", label: "Nobody" }, ...staff.map((m) => ({ value: m.id, label: m.name }))]} />
      </div>
      <Thread messages={data.messages} />
      {t.status !== "closed" && (
        <form className="grid gap-3" onSubmit={(e) => {
          e.preventDefault();
          if (reply.trim().length < 2) return;
          void run("reply", async () => { await staffReply(id, reply.trim()); setReply(""); await reload(); }, "Reply sent");
        }}>
          <TextArea label="Reply" required maxLength={3000} hint={`The customer gets this by ${how}.`} value={reply} onChange={(e) => setReply(e.target.value)} />
          <div className="flex justify-end"><Button type="submit" loading={busy === "reply"} disabled={reply.trim().length < 2 || busy !== null}>Send reply</Button></div>
        </form>
      )}
    </>
  );
}
