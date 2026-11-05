'use client';

import { useState, useTransition, type ComponentType } from 'react';
import type { AbstractIntlMessages } from 'next-intl';
import { buttonClass } from '@/components/ui/button-class';
import { useZoneStore } from '@/features/zone/store';
import { api } from '@/lib/api-client';
import type { FeedResultsProps } from '@/components/home/feed-results';
import type { Locale, PaginationMeta, ProductSummary } from '@/types/api';

interface LoadMoreFeedProps {
  locale: Locale;
  startPage: number;
  lastPage: number;
  perPage: number;
  messages: AbstractIntlMessages;
  labels: { loadMore: string; loading: string; failed: string; allShown: string };
}

/**
 * The card markup for extra pages loads with the first click, which keeps the client copy of ProductCard
 * and the translation runtime out of the homepage's first-load bundle.
 */
export function LoadMoreFeed({ locale, startPage, lastPage, perPage, messages, labels }: LoadMoreFeedProps) {
  const [page, setPage] = useState(startPage);
  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [Results, setResults] = useState<ComponentType<FeedResultsProps> | null>(null);
  const [failed, setFailed] = useState(false);
  const [pending, startTransition] = useTransition();
  const zone = useZoneStore((state) => state.code);

  const loadMore = () =>
    startTransition(async () => {
      setFailed(false);
      try {
        const [{ FeedResults }, { data }] = await Promise.all([
          import('@/components/home/feed-results'),
          api.get<ProductSummary[], PaginationMeta>('/products', {
            locale,
            zone,
            params: { page, per_page: perPage },
          }),
        ]);
        setResults(() => FeedResults);
        setProducts((current) => [...current, ...data]);
        setPage((current) => current + 1);
      } catch {
        setFailed(true);
      }
    });

  const finished = page > lastPage;

  return (
    <>
      {Results && products.length > 0 ? <Results products={products} locale={locale} messages={messages} /> : null}
      <div className="mt-4 text-center" aria-live="polite">
        {failed ? <p className="mb-2 text-body-sm text-danger">{labels.failed}</p> : null}
        {finished ? (
          <p className="text-body-sm text-muted">{labels.allShown}</p>
        ) : (
          <button
            type="button"
            onClick={loadMore}
            disabled={pending}
            className={`${buttonClass('outline', 'lg')} w-full disabled:opacity-60 sm:w-auto`}
          >
            {pending ? labels.loading : labels.loadMore}
          </button>
        )}
      </div>
    </>
  );
}

