import { useMessages, useTranslations } from 'next-intl';
import { LoadMoreFeed } from '@/components/home/load-more-feed';
import { ProductCard } from '@/components/product/product-card';
import { SectionHeading } from '@/components/ui/section-heading';
import type { Locale, ProductRailSectionData } from '@/types/api';

export const FEED_GRID_CLASS = 'grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 xl:grid-cols-6';
export const FEED_CELL_CLASS = '-mb-px -me-px border-b border-e border-border';

export function ProductFeed({ section, locale }: { section: ProductRailSectionData; locale: Locale }) {
  const t = useTranslations('home.feed');
  const messages = useMessages();
  const id = `feed-${section.id}-title`;
  const { current_page: page, last_page: lastPage, per_page: perPage } = section.pagination;

  return (
    <section aria-labelledby={id} className="page-container">
      <SectionHeading id={id} title={section.title ?? ''} />
      <div className="overflow-hidden rounded border border-border bg-surface">
        <ul className={FEED_GRID_CLASS}>
          {section.products.map((product) => (
            <li key={product.id} className={FEED_CELL_CLASS}>
              <ProductCard product={product} />
            </li>
          ))}
        </ul>
      </div>
      <LoadMoreFeed
        locale={locale}
        startPage={page + 1}
        lastPage={lastPage}
        perPage={perPage}
        messages={{ product: messages.product }}
        labels={{ loadMore: t('loadMore'), loading: t('loading'), failed: t('loadFailed'), allShown: t('allShown') }}
      />
    </section>
  );
}

