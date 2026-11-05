import type { MetadataRoute } from 'next';
import { IS_NOINDEX, SITE_URL } from '@/lib/constants';

export default function robots(): MetadataRoute.Robots {
  if (IS_NOINDEX) return { rules: { userAgent: '*', disallow: '/' } };

  return {
    rules: {
      userAgent: '*',
      disallow: ['/cart', '/checkout', '/account', '/seller', '/admin', '/search', '/*?*sort='],
    },
    sitemap: `${SITE_URL}/sitemap.xml`,
  };
}

