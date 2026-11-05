import { getImageProps } from 'next/image';
import { preload } from 'react-dom';
import { CodSlip } from '@/components/home/cod-slip';
import { HeroSlider } from '@/components/home/hero-slider';
import { LocaleLink } from '@/components/ui/locale-link';
import { useTranslations } from 'next-intl';
import type { Banner, HeroSectionData, Locale } from '@/types/api';

const DESKTOP_MIN_WIDTH = 768;
const DESKTOP_SIZE = { width: 1600, height: 500 };
const MOBILE_SIZE = { width: 800, height: 600 };

function Slide({ banner, priority }: { banner: Banner; priority: boolean }) {
  const shared = { alt: banner.alt, priority };
  const { props: desktop } = getImageProps({
    ...shared,
    ...DESKTOP_SIZE,
    src: banner.image_path,
    sizes: '(min-width: 1280px) 880px, 100vw',
  });
  const { props: mobile } = getImageProps({ ...shared, ...MOBILE_SIZE, src: banner.image_mobile_path, sizes: '100vw' });

  if (priority) {
    // <picture> art direction gets no automatic preload, and this is the page's LCP image.
    preload(banner.image_mobile_path, {
      as: 'image',
      fetchPriority: 'high',
      media: `(max-width: ${DESKTOP_MIN_WIDTH - 1}px)`,
    } as Parameters<typeof preload>[1]);
    preload(banner.image_path, {
      as: 'image',
      fetchPriority: 'high',
      media: `(min-width: ${DESKTOP_MIN_WIDTH}px)`,
    } as Parameters<typeof preload>[1]);
  }

  return (
    <LocaleLink href={banner.link} className="block h-full">
      <picture>
        <source media={`(min-width: ${DESKTOP_MIN_WIDTH}px)`} srcSet={desktop.srcSet ?? desktop.src} />
        {/* eslint-disable-next-line jsx-a11y/alt-text -- getImageProps supplies alt */}
        <img {...mobile} className="h-full w-full object-cover" />
      </picture>
    </LocaleLink>
  );
}

export function HeroSection({ section, locale }: { section: HeroSectionData; locale: Locale }) {
  const t = useTranslations('common.carousel');

  return (
    <section className="page-container grid gap-3 xl:grid-cols-[minmax(0,1fr)_384px]">
      <HeroSlider
        autoplayMs={section.config.autoplay_ms}
        locale={locale}
        labels={{
          region: t('label'),
          previous: t('previous'),
          next: t('next'),
          pause: t('pause'),
          play: t('play'),
          goTo: t('goTo', { number: '{number}' }),
        }}
        slides={section.banners.map((banner, index) => (
          <Slide key={banner.id} banner={banner} priority={index === 0} />
        ))}
      />
      <CodSlip locale={locale} />
    </section>
  );
}

