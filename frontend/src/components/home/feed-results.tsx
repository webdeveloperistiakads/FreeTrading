'use client';

import { NextIntlClientProvider, type AbstractIntlMessages } from 'next-intl';
import { ProductCard } from '@/components/product/product-card';
import { Rail } from '@/components/shared/rail';
import type { Locale, ProductSummary } from '@/types/api';

export interface FeedResultsProps {
  products: ProductSummary[];
  locale: Locale;
  messages: AbstractIntlMessages;
}

export interface ShelfResultsProps extends FeedResultsProps {
  labels: { back: string; forward: string };
}

/** Grid for the "Just for you" pages after the first. */
export function FeedResults({ products, locale, messages }: FeedResultsProps) {
  return (
    <NextIntlClientProvider locale={locale} messages={messages} timeZone="Asia/Dhaka">
      <div className="-mt-px overflow-hidden rounded border border-border bg-surface">
        <ul className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 xl:grid-cols-6">
          {products.map((product) => (
            <li key={product.id} className="-mb-px -me-px border-b border-e border-border">
              <ProductCard product={product} />
            </li>
          ))}
        </ul>
      </div>
    </NextIntlClientProvider>
  );
}

/** Shelf for a best-seller tab that was loaded after the page. */
export function ShelfResults({ products, locale, messages, labels }: ShelfResultsProps) {
  return (
    <NextIntlClientProvider locale={locale} messages={messages} timeZone="Asia/Dhaka">
      <Rail labels={labels}>
        <ul className="flex">
          {products.map((product) => (
            <li
              key={product.id}
              className="w-[44%] shrink-0 border-e border-border last:border-e-0 sm:w-[31%] md:w-1/4 lg:w-1/5 xl:w-1/6"
            >
              <ProductCard product={product} />
            </li>
          ))}
        </ul>
      </Rail>
    </NextIntlClientProvider>
  );
}

