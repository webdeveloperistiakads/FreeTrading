import { useLocale, useTranslations } from 'next-intl';
import { number } from '@/lib/format';
import type { Locale, ProductSummary } from '@/types/api';

const SELLING_FAST_RATIO = 0.6;

export function StockBar({ campaign }: { campaign: NonNullable<ProductSummary['campaign']> }) {
  const locale = useLocale() as Locale;
  const t = useTranslations('product.card');
  const { sold, stock_cap: cap } = campaign;
  const ratio = Math.min(sold / cap, 1);
  const values = { sold: number(sold, locale), cap: number(cap, locale) };

  return (
    <div className="mt-2">
      <div
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={cap}
        aria-valuenow={sold}
        aria-label={t('stockLabel', values)}
        className="h-1.5 overflow-hidden rounded-full bg-sale-soft"
      >
        <div className="h-full origin-left rounded-full bg-sale" style={{ transform: `scaleX(${ratio})` }} />
      </div>
      <p className="tabular mt-1 flex flex-wrap justify-between gap-x-2 text-caption text-muted">
        <span aria-hidden>{t('stockCap', values)}</span>
        {ratio >= SELLING_FAST_RATIO ? <span className="text-sale">{t('sellingFast')}</span> : null}
      </p>
    </div>
  );
}

