import { useTranslations } from 'next-intl';
import { Heart, User } from 'lucide-react';
import { CartLink } from '@/components/layout/cart-link';
import { LanguageToggle } from '@/components/layout/language-toggle';
import { MegaMenu } from '@/components/layout/mega-menu';
import { SearchForm } from '@/components/layout/search-form';
import { ThemeToggle } from '@/components/layout/theme-toggle';
import { ZonePicker } from '@/components/layout/zone-picker';
import { LocaleLink } from '@/components/ui/locale-link';
import type { Locale, MenuNode, Zone } from '@/types/api';

interface HeaderProps {
  locale: Locale;
  menu: MenuNode[];
  zones: Zone[];
}

const ICON_LINK =
  'grid size-11 place-items-center rounded text-text hover:bg-surface-2';

export function Header({ locale, menu, zones }: HeaderProps) {
  const t = useTranslations('common');

  const zoneLabels = {
    deliverTo: t('header.deliverTo'),
    title: t('header.chooseZone'),
    help: t('header.zoneHelp'),
  };
  const themeLabels = {
    label: t('theme.label'),
    light: t('theme.light'),
    dark: t('theme.dark'),
    system: t('theme.system'),
  };
  const languageLabels = {
    en: t('language.en'),
    bn: t('language.bn'),
    switchToEn: t('language.switchToEn'),
    switchToBn: t('language.switchToBn'),
  };
  const cartLabels = { cart: t('header.cart'), withCount: t('header.cartWithCount') };

  const wordmark = (
    <LocaleLink href="/" className="text-h1 font-bold text-primary">
      {t('brand.wordmark')}
    </LocaleLink>
  );

  return (
    <header className="border-b border-border bg-surface">
      <a
        href="#main"
        className="absolute start-2 top-2 z-50 -translate-y-20 rounded bg-primary px-4 py-2 text-on-primary focus:translate-y-0"
      >
        {t('header.skipToContent')}
      </a>

      {/* Below lg: wordmark, the controls a Bangla reader needs at once, then search. */}
      <div className="page-container lg:hidden">
        <div className="flex h-[52px] items-center gap-1">
          <span className="me-auto">{wordmark}</span>
          <ZonePicker zones={zones} locale={locale} labels={zoneLabels} compact />
          <LanguageToggle locale={locale} labels={languageLabels} />
          <ThemeToggle labels={themeLabels} />
          <CartLink locale={locale} labels={cartLabels} />
        </div>
        <div className="pb-2">
          <SearchForm locale={locale} menu={menu} />
        </div>
      </div>

      <div className="hidden lg:block">
        <div className="border-b border-border">
          <div className="page-container flex h-9 items-center gap-5 text-body-sm">
            <ZonePicker zones={zones} locale={locale} labels={zoneLabels} />
            <span className="ms-auto" />
            <LocaleLink href="/seller/register" className="hover:underline">
              {t('header.sell')}
            </LocaleLink>
            <LocaleLink href="/track" className="hover:underline">
              {t('header.track')}
            </LocaleLink>
            <LocaleLink href="/page/help" className="hover:underline">
              {t('header.help')}
            </LocaleLink>
            <LanguageToggle locale={locale} labels={languageLabels} />
            <ThemeToggle labels={themeLabels} />
          </div>
        </div>
        <div className="page-container flex h-[68px] items-center gap-8">
          {wordmark}
          <div className="flex-1">
            <SearchForm locale={locale} menu={menu} withScope />
          </div>
          <div className="flex items-center gap-1">
            <LocaleLink href="/account/wishlist" aria-label={t('header.wishlist')} className={ICON_LINK}>
              <Heart aria-hidden size={24} strokeWidth={1.75} />
            </LocaleLink>
            <LocaleLink href="/account" aria-label={t('header.account')} className={ICON_LINK}>
              <User aria-hidden size={24} strokeWidth={1.75} />
            </LocaleLink>
            <CartLink locale={locale} labels={cartLabels} />
          </div>
        </div>
        <MegaMenu
          locale={locale}
          label={t('header.categoriesLabel')}
          nodes={menu.map((node) => ({
            ...node,
            allLabel: t('header.shopAllIn', { category: node.name }),
            openLabel: t('header.openCategory', { category: node.name }),
          }))}
        />
      </div>
    </header>
  );
}

