import { useTranslations } from 'next-intl';
import { ProductShelf } from '@/components/home/product-shelf';
import { Countdown } from '@/components/shared/countdown';
import { TextLink } from '@/components/ui/text-link';
import type { FlashSaleSectionData, Locale } from '@/types/api';

export function FlashSale({ section, locale }: { section: FlashSaleSectionData; locale: Locale }) {
  const t = useTranslations('home.flash');

  return (
    <section aria-labelledby="flash-title" className="page-container">
      <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        <h2 id="flash-title" className="text-h2 text-sale">
          {section.title}
        </h2>
        <Countdown
          endsAt={section.config.ends_at}
          locale={locale}
          labels={{
            hours: t('hours'),
            minutes: t('minutes'),
            seconds: t('seconds'),
            timer: t('timerLabel', { time: '{time}' }),
          }}
        />
        <span className="ms-auto">
          <TextLink href={`/campaign/${section.config.campaign_slug}`}>{t('cta')}</TextLink>
        </span>
      </div>
      <ProductShelf products={section.products} variant="flash" />
    </section>
  );
}

