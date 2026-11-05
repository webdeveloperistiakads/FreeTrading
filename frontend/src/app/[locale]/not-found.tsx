import { useTranslations } from 'next-intl';
import { getLocale } from 'next-intl/server';
import { PackageOpen } from 'lucide-react';
import { StoreShell } from '@/components/layout/store-shell';
import { LocaleLink } from '@/components/ui/locale-link';
import { buttonClass } from '@/components/ui/button-class';
import type { Locale } from '@/types/api';

function ComingSoon() {
  const t = useTranslations('errors.comingSoon');
  return (
    <div className="page-container grid min-h-[60vh] place-items-center py-12">
      <div className="max-w-md text-center">
        <PackageOpen aria-hidden size={40} strokeWidth={1.75} className="mx-auto text-muted" />
        <h1 className="mt-4 text-h1">{t('title')}</h1>
        <p className="mt-2 text-muted">{t('body')}</p>
        <LocaleLink href="/" className={`mt-6 ${buttonClass('primary', 'lg')}`}>
          {t('home')}
        </LocaleLink>
      </div>
    </div>
  );
}

// Every route that is not built yet lands here through [locale]/[...rest]. The not-found boundary sits
// above the storefront layout (folder.md), so it brings the shell with it.
export default async function NotFound() {
  const locale = (await getLocale()) as Locale;
  return (
    <StoreShell locale={locale}>
      <ComingSoon />
    </StoreShell>
  );
}

