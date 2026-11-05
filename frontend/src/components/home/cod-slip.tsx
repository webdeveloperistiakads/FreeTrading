import { useTranslations } from 'next-intl';
import { BadgeCheck, HandCoins, RotateCcw, Truck } from 'lucide-react';
import { money } from '@/lib/format';
import type { Locale } from '@/types/api';

const ADVANCE_PAYMENT_POISHA = 0;

/**
 * The page's one bold element: the trust promise as a parcel label. Advance payment is shown as ৳0 because
 * COD is the only method at launch (business-rule.md §4), which answers the prepaid-scheme fear head on.
 */
export function CodSlip({ locale }: { locale: Locale }) {
  const t = useTranslations('home.slip');

  const promises = [
    { key: 'cod', Icon: HandCoins },
    { key: 'verified', Icon: BadgeCheck },
    { key: 'returns', Icon: RotateCcw },
    { key: 'delivery', Icon: Truck },
  ] as const;

  return (
    <div className="flex flex-col rounded-lg border border-border-strong bg-surface">
      <div className="px-4 pb-3 pt-3 xl:pb-4 xl:pt-4">
        <h1 className="text-h2">{t('headline')}</h1>
        <p className="mt-1 hidden text-body-sm text-muted md:block">{t('inspect')}</p>
        <p className="mt-1 flex items-baseline justify-between gap-3 md:mt-2">
          <span className="text-body-sm font-medium">{t('advanceLabel')}</span>
          <span className="tabular text-price-lg text-primary">{money(ADVANCE_PAYMENT_POISHA, locale)}</span>
        </p>
      </div>
      <div className="slip-tear" />
      <ul
        aria-label={t('promisesLabel')}
        className="grid flex-1 grid-cols-2 content-center gap-x-3 gap-y-2 px-4 py-3 md:grid-cols-4 xl:grid-cols-1"
      >
        {promises.map(({ key, Icon }) => (
          <li key={key} className="flex items-start gap-2 text-body-sm font-medium leading-tight">
            <Icon aria-hidden size={16} strokeWidth={1.75} className="mt-0.5 shrink-0 text-success" />
            {t(key)}
          </li>
        ))}
      </ul>
    </div>
  );
}

