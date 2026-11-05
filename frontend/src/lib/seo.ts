import type { Metadata } from 'next';
import type { Faq, Locale, PublicSettings } from '@/types/api';
import { IS_NOINDEX, SITE_URL } from '@/lib/constants';
import { localePath } from '@/lib/utils';

const OG_IMAGE = '/images/og-default.png';

interface MetadataInput {
  locale: Locale;
  path: string;
  title: string;
  description: string;
  ogImageAlt: string;
}

export function buildMetadata({ locale, path, title, description, ogImageAlt }: MetadataInput): Metadata {
  const url = (target: Locale) => `${SITE_URL}${localePath(target, path)}`;
  const image = { url: OG_IMAGE, width: 1200, height: 630, alt: ogImageAlt };

  return {
    metadataBase: new URL(SITE_URL),
    title,
    description,
    alternates: {
      canonical: url(locale),
      languages: { en: url('en'), bn: url('bn'), 'x-default': url('en') },
    },
    openGraph: {
      type: 'website',
      siteName: 'Freya',
      title,
      description,
      url: url(locale),
      locale: locale === 'bn' ? 'bn_BD' : 'en_US',
      images: [image],
    },
    twitter: { card: 'summary_large_image', title, description, images: [image] },
    robots: IS_NOINDEX ? { index: false, follow: false } : undefined,
  };
}

export function organizationJsonLd(settings: PublicSettings) {
  return {
    '@context': 'https://schema.org',
    '@type': 'Organization',
    name: settings.site_name,
    url: SITE_URL,
    logo: `${SITE_URL}/icons/icon-512.png`,
    contactPoint: {
      '@type': 'ContactPoint',
      telephone: settings.hotline,
      email: settings.support_email,
      contactType: 'customer support',
      areaServed: 'BD',
      availableLanguage: ['English', 'Bengali'],
    },
  };
}

export function websiteJsonLd(locale: Locale, name: string) {
  return {
    '@context': 'https://schema.org',
    '@type': 'WebSite',
    name,
    url: `${SITE_URL}${localePath(locale, '/')}`,
    inLanguage: locale,
    potentialAction: {
      '@type': 'SearchAction',
      target: { '@type': 'EntryPoint', urlTemplate: `${SITE_URL}${localePath(locale, '/search')}?q={search_term_string}` },
      'query-input': 'required name=search_term_string',
    },
  };
}

export function faqJsonLd(faqs: Faq[]) {
  return {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: faqs.map((faq) => ({
      '@type': 'Question',
      name: faq.question,
      acceptedAnswer: { '@type': 'Answer', text: faq.answer },
    })),
  };
}

