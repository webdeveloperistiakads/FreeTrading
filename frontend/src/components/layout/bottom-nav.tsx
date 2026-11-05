import { useTranslations } from 'next-intl';
import { BottomNavLink } from '@/components/layout/bottom-nav-link';
import type { Locale } from '@/types/api';

export function BottomNav({ locale }: { locale: Locale }) {
  const t = useTranslations('common.nav');

  return (
    <nav aria-label={t('label')} className="fixed inset-x-0 bottom-0 z-30 border-t border-border bg-surface lg:hidden">
      <ul className="grid grid-cols-5">
        <BottomNavLink href="/" icon="home" label={t('home')} locale={locale} />
        <BottomNavLink href="/#categories" icon="categories" label={t('categories')} locale={locale} />
        <BottomNavLink href="/cart" icon="cart" label={t('cart')} locale={locale} />
        <BottomNavLink href="/account/orders" icon="orders" label={t('orders')} locale={locale} />
        <BottomNavLink href="/account" icon="account" label={t('account')} locale={locale} />
      </ul>
    </nav>
  );
}

