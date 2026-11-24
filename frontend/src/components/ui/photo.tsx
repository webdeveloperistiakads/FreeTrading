"use client";

import Image from "next/image";
import { useState } from "react";
import { cn } from "@/lib/utils";
import { fallbackIcon } from "@/components/ui/fallback-icon";

/**
 * Photo with a shimmer while it loads and a safety net if it fails: a soft neutral gradient with a muted duotone icon.
 * With every photo in place the fallback is never visible (scripts/check-images.mjs guards that).
 */
export function Photo({
  src,
  alt,
  className,
  fit = "cover",
  sizes = "(max-width: 768px) 50vw, 300px",
  priority,
  fallbackFor,
}: {
  src?: string;
  alt: string;
  className?: string;
  fit?: "cover" | "contain";
  sizes?: string;
  priority?: boolean;
  /** Category slug: picks the safety-net icon shown if the photo fails. */
  fallbackFor?: string;
}) {
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const FallbackIcon = fallbackIcon(fallbackFor);
  const showImage = Boolean(src) && !failed;
  return (
    <div className={cn("relative overflow-hidden bg-page", showImage && !loaded && "skeleton", className)}>
      {showImage ? (
        <Image
          ref={(el) => {
            if (el && el.complete && el.naturalWidth > 0) setLoaded(true); // cached image: onLoad may already have fired
          }}
          src={src as string}
          alt={alt}
          fill
          sizes={sizes}
          priority={priority}
          loading={priority ? undefined : "lazy"}
          onLoad={() => setLoaded(true)}
          onError={() => setFailed(true)}
          className={cn(fit === "cover" ? "object-cover" : "object-contain", "transition-opacity duration-300", loaded ? "opacity-100" : "opacity-0")}
        />
      ) : (
        <div className="flex size-full items-center justify-center bg-gradient-to-br from-black/[0.04] to-black/[0.10] text-muted dark:from-white/[0.04] dark:to-white/[0.09]" role="img" aria-label={alt}>
          <FallbackIcon size="2rem" weight="duotone" className="opacity-60" aria-hidden="true" />
        </div>
      )}
    </div>
  );
}
