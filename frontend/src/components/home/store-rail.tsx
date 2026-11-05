import { useLocale, useTranslations } from 'next-intl';
import { TierBadge } from '@/components/product/tier-badge';
import { LocaleLink } from '@/components/ui/locale-link';
import { SectionHeading } from '@/components/ui/section-heading';
import { TextLink } from '@/components/ui/text-link';
import { number } from '@/lib/format';
import type { Locale, StoreRailSectionData } from '@/types/api';

export function StoreRail({ section }: { section: StoreRailSectionData }) {
  const locale = useLocale() as Locale;
  const t = useTranslations('home.stores');

  return (
    <section aria-labelledby="stores-title" className="page-container">
      <SectionHeading id="stores-title" title={section.title ?? ''} action={<TextLink href="/stores">{t('cta')}</TextLink>} />
      <div className="no-scrollbar overflow-x-auto rounded border border-border bg-surface">
        <ul className="grid auto-cols-[230px] grid-flow-col md:grid-flow-row md:grid-cols-2 lg:grid-cols-4">
          {section.stores.map((store) => (
            <li key={store.slug} className="-mb-px -me-px border-b border-e border-border">
              <LocaleLink href={`/store/${store.slug}`} className="flex h-full items-center gap-3 p-3 hover:bg-surface-2">
                <span
                  aria-hidden
                  className="grid size-11 shrink-0 place-items-center rounded-sm bg-primary-soft text-h3 text-primary"
                >
                  {store.name.charAt(0)}
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-body-sm font-semibold">{store.name}</span>
                  <span className="flex flex-wrap items-center gap-x-2">
                    <TierBadge tier={store.tier} />
                    <span className="tabular text-caption font-normal text-muted">
                      {t('productCount', { count: number(store.products_count, locale) })}
                    </span>
                  </span>
                </span>
              </LocaleLink>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

