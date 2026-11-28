"use client";

import { Tabs, SpecTable } from "@/components/ui/overlays";
import { Check } from "@/components/ui/icons";
import { QuestionList } from "@/components/product/question-list";
import { ReviewsPanel } from "@/components/product/reviews-panel";
import type { ProductQuestion, ReviewPage } from "@/lib/api/engagement";
import type { Product, Seller } from "@/types";

export function ProductTabs({ product, seller, reviews, questions }: { product: Product; seller: Seller; reviews: ReviewPage; questions: ProductQuestion[] }) {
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
        { value: "description", label: "Description", content: <div className="grid gap-10 lg:grid-cols-2">{aboutBlock}<ReviewsPanel productId={product.id} initial={{ ...reviews, items: reviews.items.slice(0, 3), next_cursor: null }} limit={3} /></div> },
        { value: "specifications", label: "Specifications", content: <div className="max-w-xl"><SpecTable rows={specs} /></div> },
        { value: "reviews", label: `Reviews (${reviews.summary.count})`, content: <div className="max-w-2xl"><ReviewsPanel productId={product.id} initial={reviews} headingId="all-reviews" /></div> },
        { value: "questions", label: `Questions (${questions.length})`, content: <div className="max-w-2xl"><QuestionList productId={product.id} initial={questions} /></div> },
      ]}
    />
  );
}
