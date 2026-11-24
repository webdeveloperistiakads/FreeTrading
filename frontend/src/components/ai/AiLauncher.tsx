"use client";

import Image from "next/image";
import type { RefObject } from "react";
import { LiquidButton } from "@/components/ui/LiquidButton";

/**
 * The orange FT launcher (bottom-right). The animation hook drives three elements inside it:
 *  - `launcherRef`  the visible button group (squash, recoil, hide, catch-bounce)
 *  - `iconRef`      the emblem that gets cloned and fired at the centre of the screen
 *  - `puffRef`      the orange ring that bursts when the icon is fired
 * The puff lives outside the animated group so it stays visible while the launcher hides.
 */
export function AiLauncher({
  name,
  onOpen,
  onWarm,
  launcherRef,
  iconRef,
  puffRef,
  anchorRef,
}: {
  name: string;
  onOpen: () => void;
  /** Called on hover, focus and touch so three.js is already downloading before the click. */
  onWarm: () => void;
  launcherRef: RefObject<HTMLDivElement | null>;
  iconRef: RefObject<HTMLSpanElement | null>;
  puffRef: RefObject<HTMLSpanElement | null>;
  anchorRef: RefObject<HTMLDivElement | null>;
}) {
  return (
    <div ref={anchorRef} className="relative size-14">
      <span ref={puffRef} aria-hidden="true" className="pointer-events-none absolute inset-0 rounded-full border-[3px] border-brand opacity-0" />
      <div ref={launcherRef} className="relative size-14 will-change-transform">
        <LiquidButton
          type="button"
          variant="icon"
          bare
          size="none"
          onClick={onOpen}
          onPointerEnter={onWarm}
          onFocus={onWarm}
          onTouchStart={onWarm}
          aria-label={`Open ${name}`}
          aria-haspopup="dialog"
          className="size-14 shadow-float"
        >
          <span ref={iconRef} className="block size-14">
            <Image src="/brand/favicon.png" alt="" width={56} height={56} className="size-14 rounded-full" />
          </span>
          <span className="absolute -right-1 -top-1 rounded-full bg-strong px-1.5 py-0.5 text-[0.625rem] font-bold text-white">+ AI</span>
        </LiquidButton>
      </div>
    </div>
  );
}
