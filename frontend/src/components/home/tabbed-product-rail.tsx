import { useMessages, useTranslations } from 'next-intl';
import { ProductShelf } from '@/components/home/product-shelf';
import { ProductTabs } from '@/components/home/product-tabs';
import type { Locale, TabbedRailSectionData } from '@/types/api';

export function TabbedProductRail({ section, locale }: { section: TabbedRailSectionData; locale: Locale }) {
  const t = useTranslations('home');
  const carousel = useTranslations('common.carousel');
  const messages = useMessages();
  const first = section.tabs[0];

  return (
    <section aria-labelledby="best-sellers-title" className="page-container">
      <h2 id="best-sellers-title" className="mb-2 text-h2">
        {section.title}
      </h2>
      <ProductTabs
        label={t('tabs.label')}
        locale={locale}
        messages={{ product: messages.product }}
        labels={{
          back: carousel('scrollBack'),
          forward: carousel('scrollForward'),
          loading: t('feed.loading'),
          failed: t('feed.loadFailed'),
        }}
        tabs={section.tabs.map(({ key, label, category_slug }) => ({ key, label, category_slug }))}
      >
        {first ? <ProductShelf products={first.products} /> : null}
      </ProductTabs>
    </section>
  );
}

