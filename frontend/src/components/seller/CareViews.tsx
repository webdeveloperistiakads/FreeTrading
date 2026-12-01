"use client";

/** Seller Center, Phase 7: reviews (one reply) and questions (answer). */
import { useCallback, useState } from "react";
import { Button } from "@/components/ui/button";
import { SegmentedControl } from "@/components/ui/primitives";
import { TextArea } from "@/components/forms";
import { usePages, when } from "@/components/admin/kit";
import { answerQuestion, fetchShopQuestions, fetchShopReviews, replyToReview } from "@/lib/api/engagement";
import { Link } from "@/lib/view-transitions";
import { PageHead, useAction } from "./parts";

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
