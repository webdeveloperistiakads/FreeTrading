import { useLocale, useTranslations } from 'next-intl';
import { money } from '@/lib/format';
import { cn } from '@/lib/utils';
import type { Locale } from '@/types/api';

interface PriceTagProps {
  price: number;
  comparePrice?: number | null;
  size?: 'md' | 'lg';
}

export function PriceTag({ price, comparePrice, size = 'md' }: PriceTagProps) {
  const locale = useLocale() as Locale;
  const t = useTranslations('product.card');

  return (
    <p className="tabular flex flex-wrap items-baseline gap-x-1.5">
      <span className={cn(size === 'lg' ? 'text-price-lg' : 'text-price')}>{money(price, locale)}</span>
      {comparePrice ? (
        <s className="text-caption font-normal text-muted">
          <span className="sr-only">{t('comparePrice', { price: money(comparePrice, locale) })}</span>
          <span aria-hidden>{money(comparePrice, locale)}</span>
        </s>
      ) : null}
    </p>
  );
}

