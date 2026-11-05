import type { Metadata } from 'next';
import { getTranslations, setRequestLocale } from 'next-intl/server';
import { HomeSectionRenderer } from '@/components/home/home-section-renderer';
import { JsonLd } from '@/components/shared/json-ld';
import { api } from '@/lib/api-client';
import { HOME_CACHE_TAG, HOME_REVALIDATE_SECONDS } from '@/lib/constants';
import { buildMetadata, faqJsonLd, organizationJsonLd, websiteJsonLd } from '@/lib/seo';
import type { HomeSection, Locale, PublicSettings } from '@/types/api';

export const revalidate = 300;

interface PageProps {
  params: Promise<{ locale: string }>;
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'common.seo' });
  return buildMetadata({
    locale: locale as Locale,
    path: '/',
    title: t('homeTitle'),
    description: t('homeDescription'),
    ogImageAlt: t('ogImageAlt'),
  });
}

export default async function HomePage({ params }: PageProps) {
  const { locale: rawLocale } = await params;
  const locale = rawLocale as Locale;
  setRequestLocale(locale);

  const cache = { locale, revalidate: HOME_REVALIDATE_SECONDS, tags: [HOME_CACHE_TAG] };
  const [{ data: sections }, { data: settings }, t] = await Promise.all([
    api.get<HomeSection[]>('/home', cache),
    api.get<PublicSettings>('/settings/public', cache),
    getTranslations('common.seo'),
  ]);

  const faqSection = sections.find((section) => section.type === 'faq');

  return (
    <>
      <JsonLd data={organizationJsonLd(settings)} />
      <JsonLd data={websiteJsonLd(locale, t('searchUrlName'))} />
      {faqSection ? <JsonLd data={faqJsonLd(faqSection.faqs)} /> : null}
      <HomeSectionRenderer sections={sections} locale={locale} />
    </>
  );
}

