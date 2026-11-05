'use client';

import { Heart } from 'lucide-react';
import { notify } from '@/components/shared/notify';

interface WishlistButtonProps {
  labels: { named: string; loginRequired: string; login: string };
  loginHref: string;
}

/** Wishlist needs an account (api.md §6.3), so a guest tap explains that instead of pretending to save. */
export function WishlistButton({ labels, loginHref }: WishlistButtonProps) {
  return (
    <button
      type="button"
      aria-label={labels.named}
      onClick={() =>
        void notify(labels.loginRequired, {
          label: labels.login,
          onClick: () => window.location.assign(loginHref),
        })
      }
      className="absolute end-0 top-0 z-10 grid size-11 place-items-center text-text"
    >
      <span className="grid size-8 place-items-center rounded-full border border-border bg-surface">
        <Heart aria-hidden size={16} strokeWidth={1.75} />
      </span>
    </button>
  );
}

