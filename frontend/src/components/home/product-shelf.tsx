import { useTranslations } from 'next-intl';
import { ProductCard } from '@/components/product/product-card';
import { Rail } from '@/components/shared/rail';
import type { ProductSummary } from '@/types/api';

interface ProductShelfProps {
  products: ProductSummary[];
  variant?: 'default' | 'flash';
}

/** One joined sheet of hairline cells: fewer boxes on screen and more goods per swipe. */
export function ProductShelf({ products, variant = 'default' }: ProductShelfProps) {
  const t = useTranslations('common.carousel');

  return (
    <Rail labels={{ back: t('scrollBack'), forward: t('scrollForward') }}>
      <ul className="flex">
        {products.map((product) => (
          <li
            key={product.id}
            className="w-[44%] shrink-0 border-e border-border last:border-e-0 sm:w-[31%] md:w-1/4 lg:w-1/5 xl:w-1/6"
          >
            <ProductCard product={product} variant={variant} />
          </li>
        ))}
      </ul>
    </Rail>
  );
}

