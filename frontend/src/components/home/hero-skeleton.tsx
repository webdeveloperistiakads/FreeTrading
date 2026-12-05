/** The home hero while the page is on its way: the same boxes at the same sizes, so nothing jumps. */
export function HeroSkeleton() {
  return (
    <div className="container-page py-6" role="status" aria-label="Loading">
      <div className="home-hero grid gap-4 lg:h-[36.25rem] lg:grid-cols-[2fr_1fr] xl:h-[40rem]">
        <div className="skeleton h-[35rem] rounded-[1.5rem] bg-surface md:h-[33.75rem] lg:h-full" data-hero-skeleton />
        <div className="grid gap-4 md:grid-cols-2 lg:h-full lg:grid-cols-1 lg:grid-rows-[18.75rem_minmax(0,1fr)]">
          <div className="skeleton h-[18.75rem] rounded-hero bg-surface lg:h-full" />
          <div className="skeleton h-[20.25rem] rounded-hero bg-surface md:h-[18.75rem] lg:h-full" />
        </div>
      </div>
    </div>
  );
}
