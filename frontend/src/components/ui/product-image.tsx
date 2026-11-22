import Image from "next/image";
import { cn } from "@/lib/utils";
import { getIcon, tintClass } from "@/components/ui/icon-map";
import type { Product } from "@/types";

/** Real image when `images[]` exists; otherwise the design's pastel tint + thin line icon. */
export function ProductImage({
  product,
  className,
  iconSize = 56,
  alt,
}: {
  product: Pick<Product, "images" | "tint" | "icon" | "title">;
  className?: string;
  iconSize?: number;
  alt?: string;
}) {
  const Icon = getIcon(product.icon);
  const first = product.images?.[0];
  return (
    <div className={cn("relative flex items-center justify-center overflow-hidden", tintClass[product.tint], className)}>
      {first ? (
        <Image src={first} alt={alt ?? product.title} fill sizes="(max-width: 768px) 50vw, 240px" className="object-cover" />
      ) : (
        <span className="flex size-[62%] max-h-36 max-w-36 items-center justify-center rounded-full bg-white/55">
          <Icon size={iconSize} strokeWidth={1.25} className="text-ink/70" aria-hidden="true" />
        </span>
      )}
    </div>
  );
}
