import { cn } from "@/lib/utils";
import { Photo } from "@/components/ui/photo";
import type { Product } from "@/types";

/** Product photo on a light studio-grey area. If a photo fails to load: a soft gradient with the category icon. */
export function ProductImage({
  product,
  className,
  index = 0,
  fit = "cover",
  sizes,
  priority,
}: {
  product: Pick<Product, "images" | "title" | "categorySlug">;
  className?: string;
  index?: number;
  fit?: "cover" | "contain";
  sizes?: string;
  priority?: boolean;
}) {
  return (
    <Photo
      src={product.images?.[index]}
      alt={product.title}
      fallbackFor={product.categorySlug}
      fit={fit}
      sizes={sizes}
      priority={priority}
      className={className}
    />
  );
}
