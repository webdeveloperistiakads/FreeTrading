import type { ReactNode } from 'react';
import { setRequestLocale } from 'next-intl/server';
import { StoreShell } from '@/components/layout/store-shell';
import type { Locale } from '@/types/api';

export default async function StorefrontLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <StoreShell locale={locale as Locale}>{children}</StoreShell>;
}

