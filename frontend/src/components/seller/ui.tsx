"use client";

/** The pieces the redesigned Seller Center screens share. */
import { useRef } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { WarningCircle, X } from "@phosphor-icons/react";
import { Button } from "@/components/ui/button";
import { Photo } from "@/components/ui/photo";
import { Skeleton, StatusChip } from "@/components/ui/primitives";
import { toPath } from "@/lib/api/catalog";
import type { Tone } from "@/lib/seller/orders";
import { cn } from "@/lib/utils";
import "./seller.css";

/** Status as a pill: always words, never colour alone. */
export const Pill = ({ pill: [text, tone] }: { pill: readonly [string, Tone] }) => <StatusChip tone={tone} className="whitespace-nowrap">{text}</StatusChip>;

/** The product's own picture, or the neutral placeholder. */
export const Thumb = ({ url, alt = "", className }: { url: string | null | undefined; alt?: string; className?: string }) => (
  <Photo src={toPath(url)} alt={alt} sizes="64px" className={cn("size-12 shrink-0 rounded-lg", className)} />
);

export function Tile({ label, value, note, dark, name }: { label: string; value: string | number; note?: React.ReactNode; dark?: boolean; name: string }) {
  return (
    <div data-tile={name} data-dark={dark || undefined} className={cn("min-w-0 rounded-card border p-5", dark ? "border-transparent bg-strong text-white" : "border-line bg-surface")}>
      <div className={cn("text-xs font-semibold", dark ? "text-white/75" : "text-muted")}>{label}</div>
      <div className="mt-1.5 break-words text-[1.6rem] font-extrabold leading-tight">{value}</div>
      {note && <div className={cn("mt-1 text-xs", dark ? "text-white/75" : "text-muted")}>{note}</div>}
    </div>
  );
}

export function FilterPills<T extends string>({ label, options, value, onChange, counts }: { label: string; options: readonly T[]; value: T; onChange: (v: T) => void; counts?: Partial<Record<T, number | string>> }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {options.map((o) => (
        <button
          key={o}
          type="button"
          aria-pressed={o === value}
          onClick={() => onChange(o)}
          className={cn("inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-full border px-4 text-sm font-semibold transition-colors", o === value ? "border-transparent bg-strong text-white" : "border-line bg-surface hover:border-brand")}
        >
          {o}
          {counts?.[o] !== undefined && <span className={cn("rounded-full px-1.5 text-xs", o === value ? "bg-white/20" : "bg-page text-muted")}>{counts[o]}</span>}
        </button>
      ))}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="rounded-card border border-danger/30 bg-surface p-8 text-center">
      <WarningCircle size="2rem" weight="duotone" className="mx-auto text-danger" aria-hidden="true" />
      <h2 className="mt-3 text-xl">Could not load this</h2>
      <p className="mx-auto mt-1 max-w-sm text-muted">{message}</p>
      <div className="mt-5 flex justify-center"><Button onClick={onRetry}>Retry</Button></div>
    </div>
  );
}

/** Grey blocks while a screen loads. */
export function Loading({ tiles = 0, rows = 5 }: { tiles?: number; rows?: number }) {
  return (
    <div role="status" aria-label="Loading" className="space-y-4">
      {tiles > 0 && <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{Array.from({ length: tiles }, (_, i) => <Skeleton key={i} className="h-28" />)}</div>}
      <div className="space-y-2">{Array.from({ length: rows }, (_, i) => <Skeleton key={i} className="h-16" />)}</div>
    </div>
  );
}

/** Slides in from the right. Radix keeps the focus inside and closes on Escape or a tap outside. */
export function SideDrawer({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  /** What had the focus when the drawer opened: it gets the focus back. */
  const from = useRef<HTMLElement | null>(null);
  return (
    <Dialog.Root open={open} onOpenChange={(next) => !next && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="anim-overlay fixed inset-0 z-50 bg-overlay/50" />
        <Dialog.Content
          aria-describedby={undefined}
          onOpenAutoFocus={() => (from.current = document.activeElement as HTMLElement | null)}
          onCloseAutoFocus={(e) => { e.preventDefault(); from.current?.focus(); }}
          className="anim-drawer fixed inset-y-0 right-0 z-50 flex w-full max-w-[32rem] flex-col bg-surface shadow-float">
          <div className="flex items-center justify-between gap-3 border-b border-line px-5 py-3">
            <Dialog.Title className="min-w-0 break-words font-display text-lg font-extrabold">{title}</Dialog.Title>
            <Dialog.Close className="grid size-11 shrink-0 place-items-center rounded-full hover:bg-page" aria-label="Close">
              <X size="1.25rem" aria-hidden="true" />
            </Dialog.Close>
          </div>
          <div className="flex-1 overflow-y-auto p-5">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
