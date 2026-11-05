import { useTranslations } from 'next-intl';
import { HandCoins } from 'lucide-react';
import { LocaleLink } from '@/components/ui/locale-link';
import type { PublicSettings } from '@/types/api';

interface LinkColumnProps {
  id: string;
  title: string;
  links: { href: string; label: string }[];
}

function LinkColumn({ id, title, links }: LinkColumnProps) {
  return (
    <nav aria-labelledby={id}>
      <h2 id={id} className="text-body-sm font-semibold">
        {title}
      </h2>
      <ul className="mt-1">
        {links.map((link) => (
          <li key={link.href}>
            <LocaleLink href={link.href} className="flex min-h-11 items-center text-body-sm text-muted hover:text-text">
              {link.label}
            </LocaleLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function Footer({ settings }: { settings: PublicSettings }) {
  const t = useTranslations('common.footer');

  return (
    <footer className="mb-14 border-t border-border bg-surface lg:mb-0">
      <div className="page-container grid gap-6 py-8 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5">
        <div>
          <h2 className="text-body-sm font-semibold">{t('contactTitle')}</h2>
          <p className="mt-2 text-body-sm text-muted">{t('hotline', { number: settings.hotline })}</p>
          <p className="text-body-sm text-muted">{t('email', { email: settings.support_email })}</p>
        </div>
        <LinkColumn
          id="footer-shop"
          title={t('shopTitle')}
          links={[
            { href: '/campaign/flash-november', label: t('flashDeals') },
            { href: '/stores', label: t('allStores') },
            { href: '/category/electronics', label: t('electronics') },
            { href: '/category/fashion', label: t('fashion') },
            { href: '/category/groceries', label: t('groceries') },
          ]}
        />
        <LinkColumn
          id="footer-service"
          title={t('serviceTitle')}
          links={[
            { href: '/page/help', label: t('helpCentre') },
            { href: '/track', label: t('trackOrder') },
            { href: '/page/refund', label: t('returnsRefunds') },
            { href: '/page/shipping', label: t('deliveryInfo') },
          ]}
        />
        <LinkColumn
          id="footer-sell"
          title={t('sellTitle')}
          links={[
            { href: '/seller/register', label: t('sellOnFreya') },
            { href: '/seller', label: t('sellerLogin') },
          ]}
        />
        <LinkColumn
          id="footer-about"
          title={t('aboutTitle')}
          links={[
            { href: '/page/about', label: t('aboutFreya') },
            { href: '/blog', label: t('blog') },
            { href: '/page/terms', label: t('terms') },
            { href: '/page/privacy', label: t('privacy') },
          ]}
        />
      </div>
      <div className="border-t border-border">
        <div className="page-container flex flex-wrap items-center justify-between gap-x-6 gap-y-1 py-3 text-body-sm text-muted">
          <p className="flex items-center gap-2 font-medium text-text">
            <HandCoins aria-hidden size={16} strokeWidth={1.75} />
            {t('weAccept')}
          </p>
          <p>{t('copyright')}</p>
        </div>
      </div>
    </footer>
  );
}

