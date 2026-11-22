"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { trackOrder } from "@/lib/api";
import { BD_PHONE } from "@/lib/pricing";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/primitives";
import { WarningCircle } from "@/components/ui/icons";
import { TrackResult } from "@/components/order/order-card";
import type { Order } from "@/types";

const schema = z.object({
  phone: z.string().regex(BD_PHONE, "Enter a valid mobile number, like 01712345678"),
  orderId: z.string().trim().regex(/^FT-\d{6}-\d{4}$/i, "Order IDs look like FT-261109-0042"),
});
type Values = z.infer<typeof schema>;

export function TrackForm({ initialId = "" }: { initialId?: string }) {
  const [order, setOrder] = useState<Order | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [loading, setLoading] = useState(false);
  const { register, handleSubmit, formState: { errors } } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { phone: "", orderId: initialId } });

  const onSubmit = handleSubmit(async (v) => {
    setLoading(true);
    setNotFound(false);
    setOrder(null);
    const res = await trackOrder(v.phone, v.orderId);
    setLoading(false);
    if (res) setOrder(res);
    else setNotFound(true);
  });

  const input = "mt-1 w-full rounded-control border bg-surface px-3 py-2.5 text-sm";
  return (
    <div className="space-y-6">
      <form onSubmit={onSubmit} noValidate className="grid gap-4 rounded-card border border-line bg-surface p-5 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <label className="text-sm font-medium">Mobile number
          <input {...register("phone")} inputMode="tel" placeholder="01XXXXXXXXX" className={`${input} ${errors.phone ? "border-danger" : "border-line"}`} />
          {errors.phone && <span role="alert" className="mt-1 block text-xs font-normal text-danger">{errors.phone.message}</span>}
        </label>
        <label className="text-sm font-medium">Order ID
          <input {...register("orderId")} placeholder="FT-261109-0042" className={`${input} ${errors.orderId ? "border-danger" : "border-line"}`} />
          {errors.orderId && <span role="alert" className="mt-1 block text-xs font-normal text-danger">{errors.orderId.message}</span>}
        </label>
        <Button type="submit" size="lg" disabled={loading}>{loading ? "Checking…" : "Track order"}</Button>
      </form>
      {loading && <Skeleton className="h-56" />}
      {notFound && (
        <div role="alert" className="flex items-start gap-3 rounded-card border border-danger/30 bg-danger-soft p-4 text-sm text-danger">
          <WarningCircle size={22} weight="duotone" aria-hidden="true" />
          <p>We could not find an order with that phone number and order ID. Check both and try again.</p>
        </div>
      )}
      {order && <TrackResult order={order} />}
    </div>
  );
}
