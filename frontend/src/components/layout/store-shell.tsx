import type { ReactNode } from 'react';
import { BottomNav } from '@/components/layout/bottom-nav';
import { Footer } from '@/components/layout/footer';
import { Header } from '@/components/layout/header';
import { api } from '@/lib/api-client';
import { HOME_CACHE_TAG, HOME_REVALIDATE_SECONDS } from '@/lib/constants';
import type { Locale, MenuNode, PublicSettings, Zone } from '@/types/api';

export async function StoreShell({ locale, children }: { locale: Locale; children: ReactNode }) {
  const cache = { locale, revalidate: HOME_REVALIDATE_SECONDS, tags: [HOME_CACHE_TAG] };
  const [{ data: menu }, { data: zones }, { data: settings }] = await Promise.all([
    api.get<MenuNode[]>('/menu', cache),
    api.get<Zone[]>('/zones', cache),
    api.get<PublicSettings>('/settings/public', cache),
  ]);

  return (
    <>
      <Header locale={locale} menu={menu} zones={zones} />
      <main id="main" tabIndex={-1} className="pb-16 outline-none lg:pb-0">
        {children}
      </main>
      <Footer settings={settings} />
      <BottomNav locale={locale} />
    </>
  );
}

