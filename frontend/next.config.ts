import type { NextConfig } from 'next';
import createNextIntlPlugin from 'next-intl/plugin';
import { isNoindex } from './src/lib/site-config';

const withNextIntl = createNextIntlPlugin('./src/i18n/request.ts');

function apiImagePattern(): { protocol: 'http' | 'https'; hostname: string }[] {
  const url = process.env.NEXT_PUBLIC_API_URL;
  if (!url) return [];
  const { protocol, hostname } = new URL(url);
  return [{ protocol: protocol === 'http:' ? 'http' : 'https', hostname }];
}

const nextConfig: NextConfig = {
  output: 'standalone',
  // Anchors the mock flash sale's six-hour window to this build.
  env: { NEXT_PUBLIC_BUILD_TIME: String(Date.now()) },
  poweredByHeader: false,
  async headers() {
    return isNoindex() ? [{ source: '/:path*', headers: [{ key: 'X-Robots-Tag', value: 'noindex' }] }] : [];
  },
  images: {
    // Homepage placeholders are SVG; avoid platform-specific sharp binaries on cPanel.
    unoptimized: true,
    formats: ['image/webp'],
    remotePatterns: apiImagePattern(),
  },
  experimental: {
    optimizePackageImports: ['lucide-react'],
  },
};

export default withNextIntl(nextConfig);
