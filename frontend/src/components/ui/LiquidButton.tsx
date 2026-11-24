"use client";

import { Slot, Slottable } from "@radix-ui/react-slot";
import { forwardRef, useEffect, useRef, type ButtonHTMLAttributes, type PointerEvent } from "react";
import { LogoLoader } from "@/components/ui/logo-loader";
import { cn } from "@/lib/utils";

/**
 * The ONE button of the site. Every button and every button-styled link uses it, so they all share the same
 * "water filling" hover: liquid rises from the bottom like water in a glass (soft rolling wave on top), the label
 * changes colour as the water passes, the water drains on leave, and a click sends a small water-drop ripple from the
 * exact click point. All motion is `transform` (GPU only), so the button never changes size or shifts layout.
 * The look lives in globals.css (search "Liquid button"); colours come from CSS variables per variant
 * (--water, --on-water, ...), so the Light and Dark themes can adjust them.
 *
 *  variant   primary | dark | outline-dark | outline-light | light-on-orange | soft | icon
 *  asChild   render the single child (for example a Next <Link>) instead of a <button>
 *  loading   shows the small logo loader, disables the button, keeps it filled with the wave still moving
 *  bare      no resting background or border (for tiles, thumbnails and nav items); the water still fills on hover
 */
export type LiquidVariant = "primary" | "dark" | "outline-dark" | "outline-light" | "light-on-orange" | "soft" | "icon";

const sizes = {
  sm: "h-9 px-3 text-[0.8125rem]",
  md: "h-11 px-5 text-sm",
  lg: "h-12 px-6 text-[0.9375rem]",
  icon: "size-10 p-0",
  none: "",
} as const;

export interface LiquidButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: LiquidVariant;
  size?: keyof typeof sizes;
  asChild?: boolean;
  loading?: boolean;
  bare?: boolean;
}

// Wave outlines: two periods across 200 units, so sliding the 200%-wide SVG left by 50% loops seamlessly.
const WAVE_FRONT = "M0 6 Q25 0 50 6 T100 6 T150 6 T200 6 V12 H0 Z";
const WAVE_BACK = "M0 5 Q25 11 50 5 T100 5 T150 5 T200 5 V12 H0 Z";

const prefersReducedMotion = () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export const LiquidButton = forwardRef<HTMLButtonElement, LiquidButtonProps>(function LiquidButton(
  { variant = "primary", size, asChild = false, loading = false, bare = false, disabled, className, children, onPointerDown, onPointerLeave, onPointerCancel, ...rest },
  ref,
) {
  const timers = useRef<{ drain?: ReturnType<typeof setTimeout>; touch?: ReturnType<typeof setTimeout> }>({});
  useEffect(() => {
    const t = timers.current;
    return () => {
      clearTimeout(t.drain);
      clearTimeout(t.touch);
    };
  }, []);

  const isDisabled = Boolean(disabled) && !loading;
  const resolvedSize = size ?? (variant === "icon" ? "icon" : "md");
  const Comp = asChild ? Slot : "button";

  /** Click ripple: a circle grows from the exact click point and fades (500ms). */
  const ripple = (e: PointerEvent<HTMLElement>) => {
    const el = e.currentTarget;
    const layer = el.querySelector<HTMLElement>(":scope > .ripple-layer");
    if (!layer) return;
    const r = el.getBoundingClientRect();
    const diameter = Math.max(r.width, r.height);
    const drop = document.createElement("span");
    drop.className = "ripple-drop";
    Object.assign(drop.style, { width: `${diameter}px`, height: `${diameter}px`, left: `${e.clientX - r.left - diameter / 2}px`, top: `${e.clientY - r.top - diameter / 2}px` });
    layer.appendChild(drop);
    const anim = drop.animate(
      [
        { transform: "scale(0)", opacity: 0.55 },
        { transform: "scale(2.5)", opacity: 0 },
      ],
      { duration: 500, easing: "cubic-bezier(0.22, 1, 0.36, 1)" },
    );
    anim.onfinish = () => drop.remove();
  };

  const handlePointerDown = (e: PointerEvent<HTMLButtonElement>) => {
    onPointerDown?.(e);
    if (isDisabled || loading || prefersReducedMotion()) return;
    ripple(e);
    // Touch has no hover: a tap fills the water quickly (250ms), holds, then drains after 400ms.
    if (e.pointerType !== "mouse") {
      const el = e.currentTarget;
      el.setAttribute("data-hover", "");
      clearTimeout(timers.current.touch);
      timers.current.touch = setTimeout(() => {
        el.removeAttribute("data-hover");
        el.setAttribute("data-draining", "");
        clearTimeout(timers.current.drain);
        timers.current.drain = setTimeout(() => el.removeAttribute("data-draining"), 400);
      }, 650);
    }
  };

  /** While the water drains the wave keeps moving, so the "draining" flag keeps the wave animation running for 400ms. */
  const handlePointerLeave = (e: PointerEvent<HTMLButtonElement>) => {
    onPointerLeave?.(e);
    if (prefersReducedMotion() || e.pointerType !== "mouse") return;
    const el = e.currentTarget;
    el.setAttribute("data-draining", "");
    clearTimeout(timers.current.drain);
    timers.current.drain = setTimeout(() => el.removeAttribute("data-draining"), 400);
  };

  const water = (
    <>
      <span className="liquid-clip" aria-hidden="true">
        <span className="liquid">
          <svg className="wave wave-back" viewBox="0 0 200 12" preserveAspectRatio="none">
            <path d={WAVE_BACK} fill="currentColor" />
          </svg>
          <svg className="wave wave-front" viewBox="0 0 200 12" preserveAspectRatio="none">
            <path d={WAVE_FRONT} fill="currentColor" />
          </svg>
          <span className="liquid-body" />
        </span>
      </span>
      <span className="ripple-layer" aria-hidden="true" />
    </>
  );

  return (
    <Comp
      ref={ref}
      data-variant={variant}
      data-bare={bare || undefined}
      data-loading={loading || undefined}
      aria-busy={loading || undefined}
      className={cn("liquid-btn relative inline-flex items-center justify-center gap-2 rounded-control font-semibold", sizes[resolvedSize], className)}
      onPointerDown={handlePointerDown}
      onPointerLeave={handlePointerLeave}
      onPointerCancel={onPointerCancel}
      {...(asChild ? { "aria-disabled": isDisabled || undefined } : { disabled: disabled || loading })}
      {...rest}
    >
      {water}
      {asChild ? (
        <Slottable>{children}</Slottable>
      ) : loading ? (
        <>
          {/* the label stays in place (invisible) so the button keeps exactly the same width */}
          <span className="invisible inline-flex items-center justify-center gap-2">{children}</span>
          <span className="absolute inset-0 flex items-center justify-center">
            <LogoLoader size="sm" tone="current" />
          </span>
        </>
      ) : (
        children
      )}
    </Comp>
  );
});
