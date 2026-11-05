import Image from 'next/image';
import { useLocale, useTranslations } from 'next-intl';
import { Star } from 'lucide-react';
import { AddToCartButton } from '@/components/product/add-to-cart-button';
import { DeliveryLine } from '@/components/product/delivery-line';
import { PriceTag } from '@/components/product/price-tag';
import { StockBar } from '@/components/product/stock-bar';
import { TierBadge } from '@/components/product/tier-badge';
import { WishlistButton } from '@/components/product/wishlist-button';
import { LocaleLink } from '@/components/ui/locale-link';
import { number, percent, rating } from '@/lib/format';
import { localePath } from '@/lib/utils';
import type { Locale, ProductSummary } from '@/types/api';

interface ProductCardProps {
  product: ProductSummary;
  variant?: 'default' | 'flash' | 'compact';
  priority?: boolean;
}

// Rails and grids show 2 cards on phones and at most 6 on desktop.
const CARD_IMAGE_SIZES = '(min-width: 1280px) 220px, (min-width: 1024px) 200px, (min-width: 768px) 33vw, 50vw';

export function ProductCard({ product, variant = 'default', priority = false }: ProductCardProps) {
  const locale = useLocale() as Locale;
  const t = useTranslations('product');
  const { rating: score, store } = product;

  return (
    <article className="group relative flex h-full flex-col bg-surface p-2 outline outline-1 -outline-offset-1 outline-transparent transition-colors duration-fast hover:z-10 hover:outline-border-strong md:p-3">
      <div className="relative aspect-square overflow-hidden rounded-sm border border-border bg-surface">
        <Image
          src={product.image.md}
          alt={product.title}
          fill
          sizes={CARD_IMAGE_SIZES}
          priority={priority}
          placeholder={product.image.blur ? 'blur' : 'empty'}
          blurDataURL={product.image.blur || undefined}
          className="object-contain transition-transform duration-base group-hover:scale-[1.03]"
        />
        {product.discount_percent ? (
          <span className="tabular absolute start-1 top-1 rounded-sm bg-sale-soft px-1.5 py-0.5 text-caption text-sale">
            {percent(product.discount_percent, locale)}
          </span>
        ) : null}
        <WishlistButton
          loginHref={localePath(locale, '/login')}
          labels={{
            named: t('actions.wishlistNamed', { title: product.title }),
            loginRequired: t('actions.wishlistToast'),
            login: t('actions.login'),
          }}
        />
        <AddToCartButton
          item={{
            product_id: product.id,
            slug: product.slug,
            title: product.title,
            image: product.image.sm,
            price: product.price,
            store_slug: store.slug,
          }}
          labels={{
            add: t('actions.addToCart'),
            addNamed: t('actions.addToCartNamed', { title: product.title }),
            added: t('actions.addedToast'),
          }}
        />
      </div>

      {variant === 'compact' ? null : (
        <p className="mt-2 flex items-center gap-1 text-caption font-normal text-muted">
          <span className="truncate">{store.name}</span>
          <TierBadge tier={store.tier} />
        </p>
      )}

      <h3 className="mt-0.5 line-clamp-2 text-body-sm">
        {/* The ::after covers the card so the whole card is one link; the buttons sit above it. */}
        <LocaleLink href={`/product/${product.slug}`} className="after:absolute after:inset-0">
          {product.title}
        </LocaleLink>
      </h3>

      <div className="mt-1">
        <PriceTag price={product.price} comparePrice={product.compare_price} />
      </div>

      {variant === 'compact' ? null : (
        <p className="tabular mt-1 flex flex-wrap items-center gap-x-2 text-caption font-normal text-muted">
          {score.count > 0 ? (
            <span
              className="inline-flex items-center gap-0.5"
              aria-label={t('card.ratingLabel', {
                rating: rating(score.average, locale),
                count: number(score.count, locale),
              })}
              role="img"
            >
              <Star aria-hidden size={12} strokeWidth={0} className="fill-rating" />
              {rating(score.average, locale)}
              {' ('}
              {number(score.count, locale)}
              {')'}
            </span>
          ) : (
            <span className="font-medium text-primary">{t('card.new')}</span>
          )}
          {product.sold_count > 0 ? (
            <span>{t('card.soldCount', { count: number(product.sold_count, locale) })}</span>
          ) : null}
        </p>
      )}

      {variant === 'flash' && product.campaign ? <StockBar campaign={product.campaign} /> : null}
      {variant === 'default' ? <DeliveryLine delivery={product.delivery} locale={locale} /> : null}
    </article>
  );
}

