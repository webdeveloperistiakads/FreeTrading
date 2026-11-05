'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { ShoppingCart } from 'lucide-react';
import { selectItemCount, useCartStore } from '@/features/cart/store';
import { number } from '@/lib/format';
import { localePath } from '@/lib/utils';
import type { Locale } from '@/types/api';

interface CartLinkProps {
  locale: Locale;
  labels: { cart: string; withCount: string };
}

export function CartLink({ locale, labels }: CartLinkProps) {
  const count = useCartStore(selectItemCount);
  const previous = useRef(0);
  const [bump, setBump] = useState(0);

  useEffect(() => {
    void useCartStore.persist.rehydrate();
  }, []);

  useEffect(() => {
    if (count > previous.current) setBump((value) => value + 1);
    previous.current = count;
  }, [count]);

  const shown = number(count, locale);

  return (
    <Link
      href={localePath(locale, '/cart')}
      prefetch={false}
      aria-label={count > 0 ? labels.withCount.replace('{count}', shown) : labels.cart}
      className="relative grid size-11 place-items-center rounded text-text hover:bg-surface-2"
    >
      <ShoppingCart aria-hidden size={24} strokeWidth={1.75} />
      {count > 0 ? (
        <span
          key={bump}
          className="tabular cart-bump absolute end-0.5 top-0.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-primary px-1 text-caption text-on-primary"
        >
          {shown}
        </span>
      ) : null}
    </Link>
  );
}

