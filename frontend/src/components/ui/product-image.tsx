import { cn } from "@/lib/utils";
import { Photo } from "@/components/ui/photo";
import type { Product } from "@/types";

/** Real product photo in a rounded light-grey area. Falls back to a grey box with the title, never an icon. */
export function ProductImage({
  product,
  className,
  index = 0,
  fit = "cover",
  sizes,
  priority,
}: {
  product: Pick<Product, "images" | "title">;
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
      label={product.title}
      fit={fit}
      sizes={sizes}
      priority={priority}
      className={cn("bg-page [&_img]:transition-transform [&_img]:duration-300 group-hover/card:[&_img]:scale-[1.04]", className)}
    />
  );
}
