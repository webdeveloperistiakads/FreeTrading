"use client";

import Image from "next/image";
import { useState } from "react";
import { cn } from "@/lib/utils";

/**
 * Photo with a safe fallback. If the file is missing or fails to load it shows a neutral grey box with
 * the label text, never an icon.
 */
export function Photo({
  src,
  alt,
  label,
  className,
  fit = "cover",
  sizes = "(max-width: 768px) 50vw, 300px",
  priority,
}: {
  src?: string;
  alt: string;
  label?: string;
  className?: string;
  fit?: "cover" | "contain";
  sizes?: string;
  priority?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  return (
    <div className={cn("relative overflow-hidden bg-page", className)}>
      {src && !failed ? (
        <Image
          src={src}
          alt={alt}
          fill
          sizes={sizes}
          priority={priority}
          onError={() => setFailed(true)}
          className={fit === "cover" ? "object-cover" : "object-contain"}
        />
      ) : (
        <div className="flex size-full items-center justify-center bg-black/6 p-3 text-center text-[13px] font-semibold text-muted" role="img" aria-label={alt}>
          {label ?? alt}
        </div>
      )}
    </div>
  );
}
