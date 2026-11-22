import { cn } from "@/lib/utils";
import { Photo } from "@/components/ui/photo";
import { tintClass } from "@/components/ui/icon-map";
import type { Category } from "@/types";

/** Round category photo. If the photo is missing: a tinted circle with the category's first letter. */
export function CategoryPhoto({ category, className }: { category: Category; className?: string }) {
  return (
    <span className={cn("relative block shrink-0 overflow-hidden rounded-full", tintClass[category.tint], className)}>
      <Photo src={category.image} alt={category.name} label={category.name.charAt(0)} sizes="96px" className="size-full rounded-full bg-transparent" />
    </span>
  );
}
