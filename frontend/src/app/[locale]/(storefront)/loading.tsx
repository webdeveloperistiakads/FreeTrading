function SkeletonRail() {
  return (
    <div className="mt-8">
      <div className="skeleton h-6 w-44 rounded-sm" />
      <div className="mt-3 grid grid-cols-2 overflow-hidden rounded border border-border bg-surface md:grid-cols-3 lg:grid-cols-5 xl:grid-cols-6">
        {Array.from({ length: 6 }, (_, index) => (
          <div key={index} className="border-border p-3 even:border-s md:[&:nth-child(n)]:border-s">
            <div className="skeleton aspect-square rounded-sm" />
            <div className="skeleton mt-3 h-3 w-2/3 rounded-sm" />
            <div className="skeleton mt-2 h-3 rounded-sm" />
            <div className="skeleton mt-1 h-3 w-4/5 rounded-sm" />
            <div className="skeleton mt-3 h-4 w-1/2 rounded-sm" />
          </div>
        ))}
      </div>
    </div>
  );
}

export default function HomeLoading() {
  return (
    <div className="page-container pb-8 pt-3" aria-hidden>
      <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_384px]">
        <div className="skeleton aspect-[4/3] rounded-lg md:aspect-[16/5]" />
        <div className="rounded-lg border border-border bg-surface p-4">
          <div className="skeleton h-5 w-4/5 rounded-sm" />
          <div className="skeleton mt-3 h-7 w-full rounded-sm" />
          <div className="mt-4 grid grid-cols-2 gap-2 xl:grid-cols-1">
            <div className="skeleton h-8 rounded-sm" />
            <div className="skeleton h-8 rounded-sm" />
            <div className="skeleton h-8 rounded-sm" />
            <div className="skeleton h-8 rounded-sm" />
          </div>
        </div>
      </div>
      <SkeletonRail />
      <SkeletonRail />
    </div>
  );
}

