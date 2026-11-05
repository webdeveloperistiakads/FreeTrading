import type { MetadataRoute } from 'next';
import { SITE_URL } from '@/lib/constants';

// Homepage only for now. seo.md §5 sitemap index arrives with the backend's /sitemap/{type} feed.
export default function sitemap(): MetadataRoute.Sitemap {
  const en = SITE_URL;
  const bn = `${SITE_URL}/bn`;
  const alternates = { languages: { en, bn } };
  return [
    { url: en, changeFrequency: 'daily', priority: 1, alternates },
    { url: bn, changeFrequency: 'daily', priority: 1, alternates },
  ];
}

