import { cn } from "@/lib/utils";
import { Photo } from "@/components/ui/photo";
import type { Category } from "@/types";

/** Small round category photo (used in the nav). If the photo fails to load: a soft gradient with the category icon. */
export function CategoryPhoto({ category, className }: { category: Category; className?: string }) {
  return (
    <span className={cn("relative block shrink-0 overflow-hidden rounded-full", className)}>
      <Photo src={category.image} alt={category.name} fallbackFor={category.slug} sizes="96px" className="size-full rounded-full" />
    </span>
  );
}
