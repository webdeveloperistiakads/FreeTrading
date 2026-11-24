import { CapsuleSpinner } from "@/components/loading/CapsuleSpinner";
import { Skeleton } from "@/components/ui/primitives";
import "./pharmacy.css";

/** Same shape as MedicineCard: a capsule spinner in the image area, shimmer lines below. */
export function MedicineCardSkeleton() {
  return (
    <div className="mc mc-skel" aria-busy="true" aria-label="Loading medicine">
      <div className="mc-img"><CapsuleSpinner size="1.875rem" className="opacity-60" /></div>
      <div className="mc-body">
        <Skeleton className="mc-line w-1/2" />
        <Skeleton className="mc-line w-3/4" />
        <Skeleton className="mc-line w-2/3" />
        <Skeleton className="mc-line mt-2 w-1/3" />
        <Skeleton className="mt-3 h-10 w-full rounded-[0.6875rem]" />
      </div>
    </div>
  );
}
