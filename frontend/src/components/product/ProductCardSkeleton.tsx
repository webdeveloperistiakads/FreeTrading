import { Skeleton } from "@/components/ui/primitives";
import "./product-card.css";

/** Same shape as ProductCard: grey shimmer square and three rounded lines. */
export function ProductCardSkeleton() {
  return (
    <div className="pc" aria-busy="true" aria-label="Loading product">
      <Skeleton className="aspect-square w-full rounded-none" />
      <div className="pc-body gap-2">
        <Skeleton className="h-3 w-1/3 rounded-full" />
        <Skeleton className="h-4 w-full rounded-full" />
        <Skeleton className="h-4 w-2/3 rounded-full" />
        <Skeleton className="mt-1 h-5 w-1/2 rounded-full" />
      </div>
    </div>
  );
}
