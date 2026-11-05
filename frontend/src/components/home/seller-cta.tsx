import { useTranslations } from 'next-intl';
import { LocaleLink } from '@/components/ui/locale-link';
import { buttonClass } from '@/components/ui/button-class';

export function SellerCta() {
  const t = useTranslations('home.sellerCta');
  const benefits = [t('benefit1'), t('benefit2'), t('benefit3')];

  return (
    <section aria-labelledby="seller-title" className="page-container">
      <div className="grid gap-4 rounded-lg border border-border bg-surface p-4 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)_auto] md:items-center md:gap-8 md:p-6">
        <div>
          <h2 id="seller-title" className="text-h2">
            {t('title')}
          </h2>
          <p className="mt-1 text-body-sm text-muted">{t('audience')}</p>
        </div>
        <ul className="grid list-disc gap-1 ps-4 text-body-sm marker:text-primary">
          {benefits.map((benefit) => (
            <li key={benefit}>{benefit}</li>
          ))}
        </ul>
        <LocaleLink href="/seller/register" className={buttonClass('primary', 'lg')}>
          {t('button')}
        </LocaleLink>
      </div>
    </section>
  );
}

