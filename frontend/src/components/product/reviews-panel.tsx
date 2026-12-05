"use client";

import { useEffect, useState } from "react";
import { formatDate } from "@/lib/format";
import { RatingHistogram, useToast } from "@/components/ui/overlays";
import { SegmentedControl } from "@/components/ui/primitives";
import { Button } from "@/components/ui/button";
import { Check, SealCheck, Star } from "@/components/ui/icons";
import { Checkbox } from "@/components/forms";
import { apiEnabled } from "@/lib/api/client";
import { isApiId } from "@/lib/api/catalog";
import { fetchProductReviews, markHelpful, type ReviewPage, type ReviewSort } from "@/lib/api/engagement";
import { requireAuth } from "@/lib/auth/gate";
import { Link } from "@/lib/view-transitions";

const sorts = ["Newest", "Most helpful", "Top rated"] as const;
const sortKey: Record<(typeof sorts)[number], ReviewSort> = { Newest: "newest", "Most helpful": "helpful", "Top rated": "rating" };

export function Stars({ n }: { n: number }) {
  return (
    <span className="flex" role="img" aria-label={`${n} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((i) => <Star key={i} size="0.875rem" weight={i <= n ? "fill" : "regular"} className={i <= n ? "text-star" : "text-line"} aria-hidden="true" />)}
    </span>
  );
}

/** Reviews of one product. `initial` comes with the page; the browser asks again for the newest. */
export function ReviewsPanel({ productId, initial, limit, headingId = "reviews" }: { productId: string; initial: ReviewPage; limit?: number; headingId?: string }) {
  const [page, setPage] = useState(initial);
  const [sort, setSort] = useState<(typeof sorts)[number]>("Newest");
  const [photos, setPhotos] = useState(false);
  const [busy, setBusy] = useState(false);
  const push = useToast((s) => s.push);
  const live = apiEnabled && isApiId(productId);

  useEffect(() => {
    if (!live) return;
    let on = true;
    void fetchProductReviews(productId, { sort: sortKey[sort], with_photos: photos, limit }).then((p) => on && setPage(p), () => undefined);
    return () => { on = false; };
  }, [live, productId, sort, photos, limit]);

  const more = async () => {
    setBusy(true);
    try {
      const next = await fetchProductReviews(productId, { sort: sortKey[sort], with_photos: photos, cursor: page.next_cursor!, limit });
      setPage({ ...next, items: [...page.items, ...next.items] });
    } catch (e) {
      push((e as Error).message, "error");
    }
    setBusy(false);
  };
  const helpful = async (id: string) => {
    if (!requireAuth({ type: "order" })) return;
    try {
      const { helpful_count } = await markHelpful(id);
      setPage((p) => ({ ...p, items: p.items.map((r) => (r.id === id ? { ...r, helpful_count } : r)) }));
    } catch (e) {
      push((e as Error).message, "error");
    }
  };

  const { count, average, stars } = page.summary;
  return (
    <section aria-labelledby={headingId} className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id={headingId} className="text-[1.375rem]">Reviews</h2>
        <span className="flex items-center gap-1.5 rounded-full bg-success-soft px-3 py-1 text-xs font-semibold text-success"><SealCheck size="1rem" weight="fill" aria-hidden="true" />Only from delivered orders</span>
      </div>
      {count === 0 ? (
        <p className="text-sm text-muted">No reviews yet. Buyers can write one after their order is delivered, from <Link href="/account/reviews" className="font-semibold text-brand underline">My reviews</Link>.</p>
      ) : (
        <>
          <RatingHistogram score={average} total={count} counts={[5, 4, 3, 2, 1].map((s) => stars[String(s)] ?? 0) as [number, number, number, number, number]} />
          {!limit && (
            <div className="flex flex-wrap items-center gap-4">
              <SegmentedControl label="Sort reviews" options={sorts} value={sort} onChange={setSort} />
              <Checkbox label="With photos" checked={photos} onChange={(e) => setPhotos(e.target.checked)} />
            </div>
          )}
          {page.items.length === 0 ? <p className="text-sm text-muted">No reviews with photos yet.</p> : (
            <ul className="divide-y divide-line">
              {page.items.map((r) => (
                <li key={r.id} className="space-y-1.5 py-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold">{r.author}</span>
                    <span className="text-xs text-muted">{formatDate(r.created_at)}</span>
                  </div>
                  <Stars n={r.rating} />
                  {r.title && <p className="text-sm font-semibold">{r.title}</p>}
                  {r.body && <p className="text-sm">{r.body}</p>}
                  {r.photo_urls.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {r.photo_urls.map((u, i) => (
                        <a key={u} href={u} target="_blank" rel="noopener noreferrer">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src={u} alt={`Photo ${i + 1} from ${r.author}`} className="size-20 rounded-lg border border-line object-cover" />
                        </a>
                      ))}
                    </div>
                  )}
                  {r.seller_reply && <p className="rounded-lg bg-page p-3 text-sm"><b>Reply from the shop:</b> {r.seller_reply}</p>}
                  <div className="flex flex-wrap items-center gap-3">
                    {r.verified_buyer && <span className="inline-flex items-center gap-1 rounded-full bg-page px-2.5 py-1 text-[0.6875rem] font-medium text-muted"><Check size="0.75rem" weight="bold" aria-hidden="true" />Verified buyer</span>}
                    <button type="button" className="text-xs font-semibold text-muted underline" onClick={() => void helpful(r.id)}>Helpful ({r.helpful_count})</button>
                  </div>
                </li>
              ))}
            </ul>
          )}
          {!limit && page.next_cursor && <Button type="button" variant="outline" onClick={() => void more()} disabled={busy}>Show more reviews</Button>}
        </>
      )}
    </section>
  );
}
