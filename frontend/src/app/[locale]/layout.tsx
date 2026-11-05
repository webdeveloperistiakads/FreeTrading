import type { Viewport } from 'next';
import type { ReactNode } from 'react';
import { notFound } from 'next/navigation';
import { setRequestLocale } from 'next-intl/server';
import { ToasterHost } from '@/components/shared/toaster-host';
import { isLocale } from '@/i18n/config';
import { IS_NOINDEX, LOCALES, THEME_COLOR } from '@/lib/constants';
import { inter, notoBengali, taka } from '@/lib/fonts';
import { ThemeProvider } from '@/providers/theme-provider';
import '@/styles/globals.css';

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  colorScheme: 'light dark',
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: THEME_COLOR.light },
    { media: '(prefers-color-scheme: dark)', color: THEME_COLOR.dark },
  ],
};

export function generateStaticParams() {
  return LOCALES.map((locale) => ({ locale }));
}

export const metadata = {
  robots: IS_NOINDEX ? { index: false, follow: false } : undefined,
  icons: { icon: '/icons/favicon.svg', apple: '/icons/icon-192.png' },
  manifest: '/manifest.webmanifest',
};

export default async function LocaleLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  setRequestLocale(locale);

  return (
    // next-themes writes the theme class before hydration, which React would otherwise report.
    <html lang={locale} className={`${inter.variable} ${taka.variable} ${notoBengali.variable}`} suppressHydrationWarning>
      <body>
        <ThemeProvider>
          {children}
          <ToasterHost />
        </ThemeProvider>
      </body>
    </html>
  );
}

