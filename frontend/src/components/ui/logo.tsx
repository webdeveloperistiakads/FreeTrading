import Image from "next/image";
import { cn } from "@/lib/utils";

/**
 * Brand assets live in /public/brand:
 *   logo.png     full horizontal logo (dark "Trading" text, for light backgrounds)
 *   favicon.png  circular FT emblem (transparent background)
 * variant "light": the full logo. In the Deep (dark) theme it automatically switches to emblem + white text.
 * variant "dark": always emblem + white text (for dark backgrounds such as the footer).
 */
function EmblemLogo({ className }: { className?: string }) {
  return (
    <span className={cn("items-center gap-2", className)} role="img" aria-label="Freya Trading">
      <Image src="/brand/favicon.png" alt="" width={36} height={36} className="size-9" aria-hidden="true" />
      <span className="font-display text-[22px] font-extrabold tracking-tight" aria-hidden="true">
        <span className="text-brand">Freya</span> <span className="text-white">Trading</span>
      </span>
    </span>
  );
}

export function Logo({ variant = "light", className }: { variant?: "light" | "dark"; className?: string }) {
  if (variant === "dark") return <EmblemLogo className={cn("inline-flex", className)} />;
  return (
    <>
      <Image
        src="/brand/logo.png"
        alt="Freya Trading"
        width={2021}
        height={337}
        priority
        sizes="200px"
        className={cn("h-9 w-auto dark:hidden", className)}
      />
      <EmblemLogo className="hidden dark:inline-flex" />
    </>
  );
}
