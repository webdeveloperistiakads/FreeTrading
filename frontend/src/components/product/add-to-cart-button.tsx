'use client';

import { ShoppingCart } from 'lucide-react';
import { notify } from '@/components/shared/notify';
import { useCartStore, type GuestCartItem } from '@/features/cart/store';

interface AddToCartButtonProps {
  item: Omit<GuestCartItem, 'qty'>;
  labels: { add: string; addNamed: string; added: string };
}

/**
 * Full-width bar that slides up on hover-capable screens (ui.md §5); on touch screens the same button sits
 * in the image corner as an icon, because there is no hover to reveal it.
 */
export function AddToCartButton({ item, labels }: AddToCartButtonProps) {
  const add = useCartStore((state) => state.add);

  return (
    <button
      type="button"
      aria-label={labels.addNamed}
      onClick={() => {
        add(item);
        void notify(labels.added);
      }}
      className="card-cart-button"
    >
      <ShoppingCart aria-hidden size={16} strokeWidth={1.75} />
      <span className="card-cart-label">{labels.add}</span>
    </button>
  );
}

