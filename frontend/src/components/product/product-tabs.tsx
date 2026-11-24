"use client";

import { useState } from "react";
import { formatDate } from "@/lib/format";
import { Tabs, RatingHistogram, SpecTable } from "@/components/ui/overlays";
import { SegmentedControl } from "@/components/ui/primitives";
import { Check, SealCheck, Star } from "@/components/ui/icons";
import type { Product, Question, Review, Seller } from "@/types";

function histogram(rating: number, total: number): [number, number, number, number, number] {
  if (total === 128 && rating === 4.7) return [92, 24, 8, 3, 1];
  const five = Math.round(total * Math.min(0.85, Math.max(0.3, rating - 3.7)));
  const four = Math.round((total - five) * 0.55);
  const three = Math.round((total - five - four) * 0.5);
  const two = Math.round((total - five - four - three) * 0.6);
  return [five, four, three, two, Math.max(0, total - five - four - three - two)];
}

function Stars({ n }: { n: number }) {
  return (
    <span className="flex" role="img" aria-label={`${n} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((i) => <Star key={i} size="0.875rem" weight={i <= n ? "fill" : "regular"} className={i <= n ? "text-star" : "text-line"} aria-hidden="true" />)}
    </span>
  );
}

function ReviewsPanel({ product, reviews }: { product: Product; reviews: Review[] }) {
  const [filter, setFilter] = useState<"All" | "5★" | "4★" | "3★ & below">("All");
  const shown = reviews.filter((r) => filter === "All" || (filter === "5★" ? r.rating === 5 : filter === "4★" ? r.rating === 4 : r.rating <= 3));
  return (
    <section aria-labelledby="reviews" className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="reviews" className="text-[1.375rem]">Reviews</h2>
        <span className="flex items-center gap-1.5 rounded-full bg-success-soft px-3 py-1 text-xs font-semibold text-success"><SealCheck size="1rem" weight="fill" aria-hidden="true" />Only from delivered orders</span>
      </div>
      <RatingHistogram score={product.rating} total={product.reviewCount} counts={histogram(product.rating, product.reviewCount)} />
      <SegmentedControl label="Filter reviews by stars" options={["All", "5★", "4★", "3★ & below"] as const} value={filter} onChange={setFilter} />
      {shown.length === 0 ? <p className="text-sm text-muted">No reviews with this rating yet.</p> : (
        <ul className="divide-y divide-line">
          {shown.map((r) => (
            <li key={r.id} className="space-y-1.5 py-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold">{r.author} <span className="font-normal text-muted">· {r.area}</span></span>
                <span className="text-xs text-muted">{formatDate(r.date)}</span>
              </div>
              <Stars n={r.rating} />
              <p className="text-sm">{r.text}</p>
              <span className="inline-flex items-center gap-1 rounded-full bg-page px-2.5 py-1 text-[0.6875rem] font-medium text-muted"><Check size="0.75rem" weight="bold" aria-hidden="true" />{r.tag}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function QuestionList({ questions }: { questions: Question[] }) {
  return (
    <section id="questions" aria-label="Questions and answers" className="space-y-4">
      {questions.map((q) => (
        <div key={q.id} className="rounded-card border border-line bg-surface p-4">
          <p className="text-[0.9375rem] font-semibold">Q: {q.question}</p>
          <p className="mt-1 text-sm text-muted">A: {q.answer}</p>
        </div>
      ))}
    </section>
  );
}

export function ProductTabs({ product, seller, reviews, questions }: { product: Product; seller: Seller; reviews: Review[]; questions: Question[] }) {
  const about = product.about ?? [
    `Sold by ${seller.name}, a KYC-verified seller`,
    "Cash on delivery: pay the rider when it arrives",
    `${product.returnDays}-day return if unused and sealed`,
    "Delivery fee and return window shown before you order",
  ];
  const specs = product.specs ?? [
    { label: "Seller", value: seller.name },
    { label: "Return window", value: `${product.returnDays} days` },
    { label: "Payment", value: "Cash on delivery" },
    { label: "Ships from", value: seller.district },
  ];
  const aboutBlock = (
    <div className="space-y-6">
      <div>
        <h2 className="mb-3 text-[1.375rem]">About this product</h2>
        <ul className="space-y-2 text-sm">
          {about.map((a) => <li key={a} className="flex gap-2"><Check size="1.125rem" weight="bold" className="mt-0.5 shrink-0 text-brand" aria-hidden="true" />{a}</li>)}
        </ul>
      </div>
      <div><h3 className="mb-3 text-[1.0625rem]">Specifications</h3><SpecTable rows={specs} /></div>
    </div>
  );
  return (
    <Tabs
      tabs={[
        { value: "description", label: "Description", content: <div className="grid gap-10 lg:grid-cols-2">{aboutBlock}<ReviewsPanel product={product} reviews={reviews.slice(0, 3)} /></div> },
        { value: "specifications", label: "Specifications", content: <div className="max-w-xl"><SpecTable rows={specs} /></div> },
        { value: "reviews", label: `Reviews (${product.reviewCount})`, content: <div className="max-w-2xl"><ReviewsPanel product={product} reviews={reviews} /></div> },
        { value: "questions", label: `Questions (${questions.length})`, content: <div className="max-w-2xl"><QuestionList questions={questions} /></div> },
      ]}
    />
  );
}
