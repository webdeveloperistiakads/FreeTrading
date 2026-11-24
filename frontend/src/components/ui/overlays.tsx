"use client";

import * as Dialog from "@radix-ui/react-dialog";
import * as AccordionPrimitive from "@radix-ui/react-accordion";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import { CaretDown, Check, WarningCircle, X } from "@/components/ui/icons";
import { create } from "zustand";
import { useEffect } from "react";
import { Link } from "@/lib/view-transitions";
import { cn } from "@/lib/utils";
import { LiquidButton } from "@/components/ui/LiquidButton";

/* ---------- Drawer (side) and Modal (centre) share Radix Dialog ---------- */
interface OverlayProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  children: React.ReactNode;
  side?: "right" | "bottom";
}

export function Drawer({ open, onOpenChange, title, children, side = "right" }: OverlayProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="anim-overlay fixed inset-0 z-50 bg-overlay/50" />
        <Dialog.Content
          aria-describedby={undefined}
          className={cn(
            "fixed z-50 flex flex-col bg-surface shadow-float",
            side === "right" ? "anim-drawer inset-y-0 right-0 w-full max-w-[26.25rem]" : "anim-sheet inset-x-0 bottom-0 max-h-[85vh] rounded-t-hero",
          )}
        >
          <div className="flex items-center justify-between border-b border-line px-5 py-4">
            <Dialog.Title className="font-display text-lg font-extrabold">{title}</Dialog.Title>
            <Dialog.Close asChild><LiquidButton variant="icon" bare size="none" className="size-9" aria-label="Close">
              <X size="1.125rem" />
            </LiquidButton></Dialog.Close>
          </div>
          <div className="flex-1 overflow-y-auto">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function Modal({ open, onOpenChange, title, children }: OverlayProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="anim-overlay fixed inset-0 z-50 bg-overlay/50" />
        <Dialog.Content
          aria-describedby={undefined}
          className="anim-modal fixed left-1/2 top-1/2 z-50 w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-hero bg-surface p-6 shadow-float"
        >
          <div className="mb-3 flex items-start justify-between gap-4">
            <Dialog.Title className="font-display text-xl font-extrabold">{title}</Dialog.Title>
            <Dialog.Close asChild><LiquidButton variant="icon" bare size="none" className="size-9" aria-label="Close">
              <X size="1.125rem" />
            </LiquidButton></Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/* ---------- Accordion ---------- */
export function Accordion({ items }: { items: { q: string; a: React.ReactNode }[] }) {
  return (
    <AccordionPrimitive.Root type="single" collapsible className="divide-y divide-line rounded-card border border-line bg-surface">
      {items.map((it, i) => (
        <AccordionPrimitive.Item key={it.q} value={`i${i}`}>
          <AccordionPrimitive.Header>
            <AccordionPrimitive.Trigger asChild>
              <LiquidButton variant="soft" bare size="none" className="group w-full justify-between gap-4 rounded-none px-5 py-4 text-left text-sm">
                {it.q}
                <CaretDown size="1.125rem" className="shrink-0 transition-transform group-data-[state=open]:rotate-180" />
              </LiquidButton>
            </AccordionPrimitive.Trigger>
          </AccordionPrimitive.Header>
          <AccordionPrimitive.Content className="px-5 pb-4 text-sm text-muted">{it.a}</AccordionPrimitive.Content>
        </AccordionPrimitive.Item>
      ))}
    </AccordionPrimitive.Root>
  );
}

/* ---------- Tabs with orange underline ---------- */
export function Tabs({ tabs, defaultValue }: { tabs: { value: string; label: string; content: React.ReactNode }[]; defaultValue?: string }) {
  return (
    <TabsPrimitive.Root defaultValue={defaultValue ?? tabs[0]?.value}>
      <TabsPrimitive.List className="no-scrollbar flex gap-6 overflow-x-auto border-b border-line">
        {tabs.map((t) => (
          <TabsPrimitive.Trigger key={t.value} value={t.value} asChild>
            <LiquidButton
              variant="soft"
              bare
              size="none"
              className="-mb-px whitespace-nowrap rounded-none border-b-2 border-transparent px-2 py-3 text-sm [--text:var(--muted)] data-[state=active]:border-brand data-[state=active]:[--text:var(--ink)]"
            >
              {t.label}
            </LiquidButton>
          </TabsPrimitive.Trigger>
        ))}
      </TabsPrimitive.List>
      {tabs.map((t) => (
        <TabsPrimitive.Content key={t.value} value={t.value} className="pt-5">
          {t.content}
        </TabsPrimitive.Content>
      ))}
    </TabsPrimitive.Root>
  );
}

/* ---------- Toast ---------- */
export interface RichToast {
  title: string;
  body?: string;
  image?: string;
  /** milliseconds; default 5000 */
  duration?: number;
  actions?: { label: string; href?: string; onClick?: () => void; primary?: boolean }[];
}
interface ToastState {
  items: { id: number; message: string; tone: "success" | "error" }[];
  rich: (RichToast & { id: number })[];
  push: (message: string, tone?: "success" | "error") => void;
  pushRich: (toast: RichToast) => number;
  dismiss: (id: number) => void;
}
let toastId = 0;
export const useToast = create<ToastState>((set) => ({
  items: [],
  rich: [],
  push: (message, tone = "success") => {
    const id = ++toastId;
    set((s) => ({ items: [...s.items, { id, message, tone }] }));
    setTimeout(() => set((s) => ({ items: s.items.filter((t) => t.id !== id) })), 3500);
  },
  pushRich: (toast) => {
    const id = ++toastId;
    set((s) => ({ rich: [...s.rich.slice(-2), { ...toast, id }] }));
    setTimeout(() => set((s) => ({ rich: s.rich.filter((t) => t.id !== id) })), toast.duration ?? 5000);
    return id;
  },
  dismiss: (id) => set((s) => ({ items: s.items.filter((t) => t.id !== id), rich: s.rich.filter((t) => t.id !== id) })),
}));

export function Toaster() {
  const items = useToast((s) => s.items);
  const rich = useToast((s) => s.rich);
  const dismiss = useToast((s) => s.dismiss);
  return (
    <>
      <div role="status" aria-live="polite" className="pointer-events-none fixed right-4 top-4 z-[70] flex w-[min(22.5rem,calc(100vw-2rem))] flex-col gap-2">
        {rich.map((t) => (
          <div key={t.id} data-rich-toast className="toast-in pointer-events-auto flex items-center gap-3 rounded-card border border-line bg-surface p-3 shadow-float">
            {t.image ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={t.image} alt="" className="size-12 shrink-0 rounded-lg bg-page object-cover" />
            ) : (
              <span className="flex size-12 shrink-0 items-center justify-center rounded-lg bg-brand-soft text-brand"><Check size="1.375rem" weight="bold" aria-hidden="true" /></span>
            )}
            <div className="min-w-0 flex-1">
              <p className="flex items-center gap-1.5 text-sm font-bold"><Check size="0.875rem" weight="bold" className="text-success" aria-hidden="true" />{t.title}</p>
              {t.body && <p className="line-clamp-1 text-xs text-muted">{t.body}</p>}
              {t.actions && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {t.actions.map((a) =>
                    a.href ? (
                      <LiquidButton key={a.label} asChild variant={a.primary ? "primary" : "soft"} size="none" className="h-8 px-3 text-xs">
                        <Link href={a.href} onClick={() => dismiss(t.id)}>{a.label}</Link>
                      </LiquidButton>
                    ) : (
                      <LiquidButton key={a.label} type="button" variant={a.primary ? "primary" : "soft"} size="none" className="h-8 px-3 text-xs" onClick={() => { a.onClick?.(); dismiss(t.id); }}>
                        {a.label}
                      </LiquidButton>
                    ),
                  )}
                </div>
              )}
            </div>
            <LiquidButton type="button" variant="icon" bare size="none" aria-label="Dismiss" onClick={() => dismiss(t.id)} className="size-7 self-start [--text:var(--muted)]"><X size="0.875rem" /></LiquidButton>
          </div>
        ))}
      </div>
      <div role="status" aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-4 z-[60] flex flex-col items-center gap-2 px-4">
      {items.map((t) => (
        <div
          key={t.id}
          className={cn(
            "pointer-events-auto flex items-center gap-2 rounded-control px-4 py-3 text-sm font-semibold text-white shadow-float",
            t.tone === "success" ? "bg-strong" : "bg-danger",
          )}
        >
          {t.tone === "success" ? <Check size="1rem" weight="bold" aria-hidden="true" /> : <WarningCircle size="1rem" weight="bold" aria-hidden="true" />}
          {t.message}
        </div>
      ))}
    </div>
    </>
  );
}

/* ---------- Breadcrumb ---------- */
export function Breadcrumb({ items }: { items: { label: string; href?: string }[] }) {
  return (
    <nav aria-label="Breadcrumb" className="text-[0.8125rem] text-muted">
      <ol className="flex flex-wrap items-center gap-1.5">
        {items.map((it, i) => (
          <li key={it.label} className="flex items-center gap-1.5">
            {it.href ? <Link href={it.href} className="hover:text-ink hover:underline">{it.label}</Link> : <span aria-current="page" className="text-ink">{it.label}</span>}
            {i < items.length - 1 && <span aria-hidden="true">/</span>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

/* ---------- SpecTable & RatingHistogram ---------- */
export function SpecTable({ rows }: { rows: { label: string; value: string }[] }) {
  return (
    <table className="w-full overflow-hidden rounded-card border border-line text-sm">
      <tbody>
        {rows.map((r, i) => (
          <tr key={r.label} className={i % 2 === 0 ? "bg-page" : "bg-surface"}>
            <th scope="row" className="w-2/5 px-4 py-2.5 text-left font-medium text-muted">{r.label}</th>
            <td className="px-4 py-2.5 font-medium">{r.value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function RatingHistogram({ score, total, counts }: { score: number; total: number; counts: [number, number, number, number, number] }) {
  return (
    <div className="flex items-center gap-5">
      <div className="text-center">
        <div className="font-display text-5xl font-extrabold">{score.toFixed(1)}</div>
        <div className="text-xs text-muted">{total} reviews</div>
      </div>
      <div className="flex-1 space-y-1.5">
        {[5, 4, 3, 2, 1].map((star, i) => {
          const c = counts[i] ?? 0;
          return (
            <div key={star} className="flex items-center gap-2 text-xs">
              <span className="w-6 text-muted">{star}★</span>
              <span className="h-2 flex-1 overflow-hidden rounded-full bg-black/8">
                <span className="block h-full rounded-full bg-star" style={{ width: `${total ? (c / total) * 100 : 0}%` }} />
              </span>
              <span className="w-7 text-right text-muted">{c}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/** Closes an overlay on route changes etc. Small helper used by the mega-menu. */
export function useEscape(onEscape: () => void, active: boolean) {
  useEffect(() => {
    if (!active) return;
    const h = (e: KeyboardEvent) => e.key === "Escape" && onEscape();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onEscape, active]);
}
