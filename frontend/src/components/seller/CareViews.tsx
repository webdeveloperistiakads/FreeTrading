"use client";

/** Seller Center, Phase 7: returns, reviews (one reply) and questions (answer). */
import { useCallback, useState } from "react";
import { Button } from "@/components/ui/button";
import { SegmentedControl } from "@/components/ui/primitives";
import { TextArea } from "@/components/forms";
import { Table, usePages, when } from "@/components/admin/kit";
import { ReturnChip, ReturnPanel } from "@/components/returns/ReturnPanel";
import { answerQuestion, fetchShopQuestions, fetchShopReviews, replyToReview } from "@/lib/api/engagement";
import { approveShopReturn, bookReturnPickup, fetchShopReturn, fetchShopReturns, REASONS, receiveShopReturn, rejectShopReturn, type ReturnStatus } from "@/lib/api/returns";
import { Link } from "@/lib/view-transitions";
import { PageHead, useAction, useLoad } from "./parts";

const TABS: Record<string, ReturnStatus | undefined> = {
  "To decide": "requested",
  Approved: "approved",
  "Pickup booked": "pickup_booked",
  Refunded: "refunded",
  All: undefined,
};

export function SellerReturnsView() {
  const [tab, setTab] = useState("To decide");
  const load = useCallback((cursor?: string) => fetchShopReturns(TABS[tab], cursor), [tab]);
  const { items, placeholder, moreButton } = usePages(load);
  return (
    <>
      <PageHead title="Returns" text="Approve or reject within 48 hours. After that Freya decides." />
      <SegmentedControl label="Filter returns" options={Object.keys(TABS)} value={tab} onChange={setTab} />
      {placeholder ?? (
        <Table rows={items} rowKey={(r) => r.number} empty="No returns here." columns={[
          { head: "Return", cell: (r) => <Link href={`/seller/returns/${r.number}`} className="font-semibold text-brand">{r.number}</Link> },
          { head: "Item", cell: (r) => <>{r.items.map((i) => `${i.name} × ${i.qty}`).join(", ")}<span className="block text-xs text-muted">{r.seller_order_number}</span></> },
          { head: "Why", cell: (r) => REASONS[r.reason] },
          { head: "Decide until", cell: (r) => (r.status === "requested" ? when(r.seller_deadline) : "–") },
          { head: "Status", cell: (r) => <ReturnChip status={r.status} /> },
        ]} />
      )}
      {moreButton}
    </>
  );
}

export function SellerReturnView({ number }: { number: string }) {
  const load = useCallback(() => fetchShopReturn(number), [number]);
  const { data, placeholder, reload } = useLoad(load);
  return (
    <>
      <Link href="/seller/returns" className="text-sm font-semibold text-brand">← All returns</Link>
      {data ? <ReturnPanel data={data} onChange={reload} actions={{ approve: approveShopReturn, reject: rejectShopReturn, receive: receiveShopReturn, bookPickup: bookReturnPickup }} /> : placeholder}
    </>
  );
}

/** A reply box under one review or question. */
function Answer({ label, button, max, onSend }: { label: string; button: string; max: number; onSend: (text: string) => Promise<unknown> }) {
  const [value, setValue] = useState("");
  const { busy, run } = useAction();
  return (
    <form className="grid gap-2" onSubmit={(e) => {
      e.preventDefault();
      if (value.trim().length < 3) return;
      void run("send", () => onSend(value.trim()), "Sent");
    }}>
      <TextArea label={label} maxLength={max} value={value} onChange={(e) => setValue(e.target.value)} />
      <div className="flex justify-end"><Button type="submit" size="sm" loading={busy === "send"} disabled={value.trim().length < 3 || busy !== null}>{button}</Button></div>
    </form>
  );
}

const SHOW = ["Waiting for you", "All"] as const;

export function SellerReviewsView() {
  const [show, setShow] = useState<(typeof SHOW)[number]>("Waiting for you");
  const load = useCallback((cursor?: string) => fetchShopReviews(show === "Waiting for you", cursor), [show]);
  const { items, placeholder, moreButton, reload } = usePages(load);
  return (
    <>
      <PageHead title="Reviews" text="From buyers of delivered orders. You can reply to each review once; everyone sees the reply." />
      <SegmentedControl label="Filter reviews" options={SHOW} value={show} onChange={setShow} />
      {placeholder ?? (items.length === 0 ? <p className="text-sm text-muted">No reviews here.</p> : (
        <ul className="space-y-3">
          {items.map((r) => (
            <li key={r.id} className="space-y-2 rounded-card border border-line bg-surface p-4">
              <p className="text-sm font-semibold">{r.product_name} · {r.rating} of 5</p>
              <p className="text-sm">{r.title && <b>{r.title} </b>}{r.body}</p>
              <p className="text-xs text-muted">{r.author} · {when(r.created_at)}</p>
              {r.seller_reply
                ? <p className="rounded-lg bg-page p-3 text-sm"><b>Your reply:</b> {r.seller_reply}</p>
                : <Answer label="Your reply" button="Reply" max={1000} onSend={async (text) => { await replyToReview(r.id, text); await reload(); }} />}
            </li>
          ))}
        </ul>
      ))}
      {moreButton}
    </>
  );
}

export function SellerQuestionsView() {
  const [show, setShow] = useState<(typeof SHOW)[number]>("Waiting for you");
  const load = useCallback((cursor?: string) => fetchShopQuestions(show === "Waiting for you", cursor), [show]);
  const { items, placeholder, moreButton, reload } = usePages(load);
  return (
    <>
      <PageHead title="Questions" text="Shoppers ask about your products. Your answer is shown on the product page." />
      <SegmentedControl label="Filter questions" options={SHOW} value={show} onChange={setShow} />
      {placeholder ?? (items.length === 0 ? <p className="text-sm text-muted">No questions here.</p> : (
        <ul className="space-y-3">
          {items.map((q) => (
            <li key={q.id} className="space-y-2 rounded-card border border-line bg-surface p-4">
              <p className="text-xs text-muted"><Link href={`/p/${q.product_slug}`} className="font-semibold text-brand">{q.product_name}</Link> · {q.author} · {when(q.created_at)}</p>
              <p className="text-sm font-semibold">{q.body}</p>
              {q.answer
                ? <p className="rounded-lg bg-page p-3 text-sm"><b>Your answer:</b> {q.answer}</p>
                : <Answer label="Your answer" button="Answer" max={1000} onSend={async (text) => { await answerQuestion(q.id, text); await reload(); }} />}
            </li>
          ))}
        </ul>
      ))}
      {moreButton}
    </>
  );
}
