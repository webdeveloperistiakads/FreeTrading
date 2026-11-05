import { useTranslations } from 'next-intl';

export function SeoText() {
  const t = useTranslations('home.seo');

  return (
    <section aria-labelledby="seo-title" className="page-container">
      <h2 id="seo-title" className="text-h3">
        {t('title')}
      </h2>
      <div className="mt-2 grid gap-2 text-body-sm text-muted md:grid-cols-3 md:gap-6">
        <p>{t('p1')}</p>
        <p>{t('p2')}</p>
        <p>{t('p3')}</p>
      </div>
    </section>
  );
}

