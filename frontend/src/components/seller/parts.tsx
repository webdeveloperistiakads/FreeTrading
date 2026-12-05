"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { EmptyState, Skeleton, StatusChip } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlays";
import type { ParcelStatus, ProductStatus } from "@/lib/api/seller";

/** What the Seller Center adds to every page's top row (the theme switch). Empty everywhere else. */
export const HeadExtra = createContext<React.ReactNode>(null);

export function PageHead({ title, text, action }: { title: string; text?: string; action?: React.ReactNode }) {
  const extra = useContext(HeadExtra);
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="min-w-0">
        <h1 className="break-words text-[1.75rem] md:text-[2rem]">{title}</h1>
        {text && <p className="text-muted">{text}</p>}
      </div>
      {extra ? <div className="ml-auto flex flex-wrap items-center justify-end gap-3">{action}{extra}</div> : action}
    </div>
  );
}

export function Card({ title, children, label }: { title?: string; children: React.ReactNode; label?: string }) {
  return (
    <section aria-label={label ?? title} className="space-y-4 rounded-card border border-line bg-surface p-5">
      {title && <h2 className="text-[1.125rem]">{title}</h2>}
      {children}
    </section>
  );
}

/** Load once (and again with reload). Shows a skeleton, or the error with a retry button. */
export function useLoad<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reload = useCallback(async () => {
    try {
      setData(await load());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [load]);
  useEffect(() => void reload(), [reload]);
  const placeholder =
    data !== null ? null : error ? <EmptyState title="Could not load this" body={error} action={<Button onClick={() => void reload()}>Try again</Button>} /> : <Skeleton className="h-56" />;
  return { data, setData, reload, placeholder, error };
}

/** Runs one change at a time, shows the server's message when it fails. */
export function useAction() {
  const [busy, setBusy] = useState<string | null>(null);
  const push = useToast((s) => s.push);
  const run = async (name: string, job: () => Promise<unknown>, ok?: string): Promise<boolean> => {
    setBusy(name);
    try {
      await job();
      if (ok) push(ok);
      return true;
    } catch (e) {
      push((e as Error).message, "error");
      return false;
    } finally {
      setBusy(null);
    }
  };
  return { busy, run };
}

const PRODUCT: Record<ProductStatus, [string, "neutral" | "warning" | "success" | "danger" | "brand"]> = {
  draft: ["Draft", "neutral"],
  pending_review: ["In review", "warning"],
  active: ["On sale", "success"],
  rejected: ["Rejected", "danger"],
  archived: ["Off sale", "neutral"],
};
export const ProductChip = ({ status }: { status: ProductStatus }) => <StatusChip tone={PRODUCT[status][1]}>{PRODUCT[status][0]}</StatusChip>;

export const PARCEL: Record<ParcelStatus, [string, "neutral" | "warning" | "success" | "danger" | "brand"]> = {
  pending: ["To confirm", "warning"],
  confirmed: ["To pack", "brand"],
  packed: ["Packed", "brand"],
  handed_to_courier: ["With courier", "neutral"],
  out_for_delivery: ["Out for delivery", "neutral"],
  delivered: ["Delivered", "success"],
  cancelled: ["Cancelled", "neutral"],
  delivery_failed: ["Delivery failed", "danger"],
  returned_to_seller: ["Returned", "danger"],
};
export const ParcelChip = ({ status }: { status: ParcelStatus }) => <StatusChip tone={PARCEL[status][1]}>{PARCEL[status][0]}</StatusChip>;

/** "1,250.5" typed by a person -> poisha, or null when it is not a price. */
export function toPoisha(text: string): number | null {
  const value = Number(text.replace(/,/g, "").trim());
  return Number.isFinite(value) && value > 0 ? Math.round(value * 100) : null;
}
export const fromPoisha = (poisha: number | null | undefined) => (poisha ? String(poisha / 100) : "");
