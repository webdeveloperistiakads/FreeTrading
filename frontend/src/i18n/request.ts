import { getRequestConfig } from 'next-intl/server';
import { isLocale } from '@/i18n/config';
import { DEFAULT_LOCALE } from '@/lib/constants';
import type { Locale } from '@/types/api';

async function loadMessages(locale: Locale) {
  const [common, home, product, errors] = await Promise.all([
    import(`./messages/${locale}/common.json`),
    import(`./messages/${locale}/home.json`),
    import(`./messages/${locale}/product.json`),
    import(`./messages/${locale}/errors.json`),
  ]);
  return { common: common.default, home: home.default, product: product.default, errors: errors.default };
}

export default getRequestConfig(async ({ requestLocale }) => {
  const requested = await requestLocale;
  const locale = isLocale(requested) ? requested : DEFAULT_LOCALE;
  return { locale, messages: await loadMessages(locale), timeZone: 'Asia/Dhaka' };
});

