"use client";

import { Link } from "@/lib/view-transitions";
import type { ComponentProps } from "react";
import { LiquidButton, type LiquidButtonProps, type LiquidVariant } from "@/components/ui/LiquidButton";

/**
 * `Button` and `ButtonLink` are the everyday names for LiquidButton, so every call site gets the water-filling hover.
 * The old variant names still work and map onto the liquid variants:
 *   outline      -> outline-light   (white button with a border, on light backgrounds)
 *   outlineLight -> outline-dark    (transparent button with a white border, on dark backgrounds)
 *   ghost        -> soft, with no resting background
 */
type LegacyVariant = LiquidVariant | "outline" | "outlineLight" | "ghost";

function resolve(variant: LegacyVariant | undefined): { variant: LiquidVariant; bare: boolean } {
  switch (variant) {
    case "outline":
      return { variant: "outline-light", bare: false };
    case "outlineLight":
      return { variant: "outline-dark", bare: false };
    case "ghost":
      return { variant: "soft", bare: true };
    default:
      return { variant: variant ?? "primary", bare: false };
  }
}

type ButtonProps = Omit<LiquidButtonProps, "variant"> & { variant?: LegacyVariant };

export function Button({ variant, bare, ...rest }: ButtonProps) {
  const r = resolve(variant);
  return <LiquidButton variant={r.variant} bare={bare ?? r.bare} {...rest} />;
}

type ButtonLinkProps = Omit<ComponentProps<typeof Link>, "children"> & {
  variant?: LegacyVariant;
  size?: LiquidButtonProps["size"];
  bare?: boolean;
  children?: React.ReactNode;
};

/** A Next link that looks and behaves like a button (renders the <Link> itself, through asChild). */
export function ButtonLink({ variant, size, bare, className, children, ...link }: ButtonLinkProps) {
  const r = resolve(variant);
  return (
    <LiquidButton asChild variant={r.variant} size={size} bare={bare ?? r.bare} className={className}>
      <Link {...link}>{children}</Link>
    </LiquidButton>
  );
}
