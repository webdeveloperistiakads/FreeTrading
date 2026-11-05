import type { ReactElement } from 'react';
import { BannerRow } from '@/components/home/banner-row';
import { BrandRail } from '@/components/home/brand-rail';
import { CategoryShortcuts } from '@/components/home/category-shortcuts';
import { FaqAccordion } from '@/components/home/faq-accordion';
import { FlashSale } from '@/components/home/flash-sale';
import { HeroSection } from '@/components/home/hero-section';
import { ProductFeed } from '@/components/home/product-feed';
import { ProductRail } from '@/components/home/product-rail';
import { SellerCta } from '@/components/home/seller-cta';
import { SeoText } from '@/components/home/seo-text';
import { StoreRail } from '@/components/home/store-rail';
import { TabbedProductRail } from '@/components/home/tabbed-product-rail';
import type { HomeSection, HtmlSectionData, Locale } from '@/types/api';

// Hero and category tiles are on the first screen, so they always render.
const FIRST_SCREEN_SECTIONS = 2;

function HtmlBlock({ section }: { section: HtmlSectionData }): ReactElement | null {
  switch (section.config.block) {
    case 'category_shortcuts':
      return <CategoryShortcuts section={section} />;
    case 'seller_cta':
      return <SellerCta />;
    case 'seo_text':
      return <SeoText />;
    default:
      return null;
  }
}

function Section({ section, locale }: { section: HomeSection; locale: Locale }): ReactElement | null {
  switch (section.type) {
    case 'hero':
      return <HeroSection section={section} locale={locale} />;
    case 'flash_sale':
      return <FlashSale section={section} locale={locale} />;
    case 'banner_row':
      return <BannerRow section={section} />;
    case 'tabbed_rail':
      return <TabbedProductRail section={section} locale={locale} />;
    case 'store_rail':
      return <StoreRail section={section} />;
    case 'product_rail':
      return section.config.layout === 'grid' ? (
        <ProductFeed section={section} locale={locale} />
      ) : (
        <ProductRail section={section} />
      );
    case 'brand_rail':
      return <BrandRail section={section} />;
    case 'faq':
      return <FaqAccordion section={section} />;
    case 'html':
      return <HtmlBlock section={section} />;
    default:
      return null;
  }
}

/** Order comes from the data, so admins reorder sections without a code change. */
export function HomeSectionRenderer({ sections, locale }: { sections: HomeSection[]; locale: Locale }) {
  return (
    <div className="flex flex-col gap-8 pb-8 pt-3 md:gap-10">
      {sections.map((section, index) =>
        index < FIRST_SCREEN_SECTIONS ? (
          <Section key={section.id} section={section} locale={locale} />
        ) : (
          <div key={section.id} className="offscreen-section">
            <Section section={section} locale={locale} />
          </div>
        ),
      )}
    </div>
  );
}

