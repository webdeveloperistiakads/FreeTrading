"use client";

import { useCountdown } from "@/lib/time/useCountdown";

/** The "Live" pill of the home hero card. Says "Ended" when the sale is over. */
export function FlashLivePill({ endsAt }: { endsAt: string | number }) {
  const { ended } = useCountdown(endsAt);
  return (
    <span className="flex items-center gap-1.5 rounded-full bg-black/20 px-2.5 py-1 text-[0.625rem] font-bold uppercase tracking-wider backdrop-blur">
      <span className={ended ? "size-2 rounded-full bg-white/50" : "size-2 rounded-full bg-white"} />
      {ended ? "Ended" : "Live"}
    </span>
  );
}

/** The text of the bar under the hero countdown. */
export function FlashBarText({ endsAt, upToPercent }: { endsAt: string | number; upToPercent: number }) {
  const { ended } = useCountdown(endsAt);
  return <span>{ended ? "This sale has ended" : `Up to ${upToPercent}% off · limited stock`}</span>;
}
