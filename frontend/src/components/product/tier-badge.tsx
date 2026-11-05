import { useTranslations } from 'next-intl';
import { BadgeCheck, ShieldCheck } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { SellerTier } from '@/types/api';

export function TierBadge({ tier }: { tier: SellerTier }) {
  const t = useTranslations('product.tier');
  const Icon = tier === 'official' ? ShieldCheck : BadgeCheck;

  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-0.5 text-caption',
        tier === 'official' ? 'text-tier-official' : 'text-tier-verified',
      )}
    >
      <Icon aria-hidden size={14} strokeWidth={2} />
      {t(tier)}
    </span>
  );
}

