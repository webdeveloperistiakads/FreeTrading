"use client";

/** Online payments and the problems a person has to look at. Admins only; empty while nothing was paid online. */
import { useCallback, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { listPaymentProblems, listPayments, reconcilePayments, refundProblem, reviewProblem, type PaymentProblem, type PaymentRow, type ProblemStatus } from "@/lib/api/admin";
import { Button } from "@/components/ui/button";
import { PageHead, useAction } from "@/components/seller/parts";
import { adminLink } from "@/config/admin";
import { Chip, Filter, Table, text, tk, usePages, useDialog, when } from "./kit";

const PAYMENT_TABS: Record<string, PaymentRow["status"] | undefined> = { All: undefined, Paid: "paid", Pending: "pending", "To check": "review", Refunded: "refunded" };

const orderLink = (number: string | null) =>
  number ? <Link href={adminLink(`orders/${number}`)} className="font-semibold text-brand">{number}</Link> : <span className="text-muted">unknown</span>;

export function Payments() {
  const [tab, setTab] = useState("All");
  const load = useCallback((cursor?: string) => listPayments(PAYMENT_TABS[tab], cursor), [tab]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Online payments" text="Every attempt to pay online, newest first. Cash on delivery is on the order itself." />
      <Filter label="Payment status" choices={PAYMENT_TABS} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(p) => p.id} empty="No online payments." columns={[
          { head: "Order", cell: (p) => orderLink(p.order_number) },
          { head: "Started", cell: (p) => <span className="whitespace-nowrap">{when(p.created_at)}</span> },
          { head: "Method", cell: (p) => p.method },
          { head: "Amount", cell: (p) => <><b>{p.amount_display}</b>{p.paid_poisha !== null && p.paid_poisha !== p.amount_poisha && <span className="block text-xs text-danger">paid {tk(p.paid_poisha)}</span>}{p.refunded_poisha > 0 && <span className="block text-xs text-muted">refunded {tk(p.refunded_poisha)}</span>}</> },
          { head: "Status", cell: (p) => <Chip status={p.status} /> },
          { head: "Reference", cell: (p) => <span className="block max-w-[14rem] truncate text-xs">{p.reference ?? p.provider_payment_id ?? "–"}</span> },
        ]} />
      )}
      {moreButton}
    </>
  );
}

const PROBLEM_TABS: Record<string, ProblemStatus | undefined> = { Open: "open", Reviewed: "reviewed", All: undefined };

const KINDS: Record<PaymentProblem["kind"], string> = {
  amount_mismatch: "Wrong amount",
  paid_after_cancel: "Paid after cancel",
  paid_twice: "Paid twice",
  refund_due: "Money to send back",
  missing_here: "Was not recorded",
  missing_there: "Company has no payment",
  refund_mismatch: "Refunds differ",
  unknown_payment: "Unknown payment",
};

export function PaymentProblems() {
  const [tab, setTab] = useState("Open");
  const load = useCallback((cursor?: string) => listPaymentProblems(PROBLEM_TABS[tab], cursor), [tab]);
  const { items, placeholder, moreButton, reload } = usePages(load);
  const { ask, dialog } = useDialog();
  const { busy, run } = useAction();
  return (
    <>
      <PageHead
        title="Payment problems"
        text="Money that needs a person. Nothing here is accepted or sent back by itself."
        action={<Button variant="outline" loading={busy === "check"} onClick={() => void run("check", async () => { await reconcilePayments(); await reload(); }, "Compared with the payment companies")}>Compare now</Button>}
      />
      <Filter label="Problem status" choices={PROBLEM_TABS} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(p) => p.id} empty="No payment problems." columns={[
          { head: "Order", cell: (p) => <>{orderLink(p.order_number)}<span className="block text-xs text-muted">{when(p.created_at)}</span></> },
          { head: "Problem", cell: (p) => <><b>{KINDS[p.kind]}</b><span className="block max-w-[22rem] text-xs text-muted">{p.detail}</span>{p.note && <span className="block text-xs">Note: {p.note}</span>}{p.refund_reference && <span className="block text-xs">Sent back: {p.refund_reference}</span>}</> },
          { head: "Money", cell: (p) => <span className="whitespace-nowrap text-xs">{p.expected_poisha !== null && <span className="block">expected {tk(p.expected_poisha)}</span>}{p.actual_poisha !== null && <span className="block">company says {tk(p.actual_poisha)}</span>}{p.refund_poisha !== null && <span className="block font-semibold">owed back {tk(p.refund_poisha)}</span>}</span> },
          { head: "Status", cell: (p) => <Chip status={p.status} /> },
          { head: "", cell: (p) => p.status === "open" && (
            <div className="flex justify-end gap-2">
              {p.can_refund && <Button size="sm" onClick={() => ask({ title: `Send ${tk(p.refund_poisha)} back?`, text: "The payment company sends it to the customer. This cannot be undone.", submit: "Send refund", onSubmit: async () => { await refundProblem(p.id); await reload(); } })}>Refund</Button>}
              <Button size="sm" variant="ghost" onClick={() => ask({ title: "Mark as reviewed", submit: "Mark reviewed", fields: [{ name: "note", label: "What you found or did", type: "textarea", required: true }], onSubmit: async (v) => { await reviewProblem(p.id, text(v, "note")); await reload(); } })}>Reviewed</Button>
            </div>
          ) },
        ]} />
      )}
      {moreButton}
      {dialog}
    </>
  );
}
