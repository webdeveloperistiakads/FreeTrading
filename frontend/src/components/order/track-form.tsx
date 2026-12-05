"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { fetchTracking, type TrackOut } from "@/lib/api/orders";
import { ApiError } from "@/lib/api/client";
import { ORDER_ID_RE } from "@/lib/track";
import { BD_PHONE } from "@/lib/pricing";
import { Hash } from "@phosphor-icons/react";
import { PhoneInput, SubmitButton, TextInput } from "@/components/forms";
import { Controller } from "react-hook-form";
import { Skeleton } from "@/components/ui/primitives";
import { WarningCircle } from "@/components/ui/icons";
import { TrackResult } from "@/components/order/order-card";

const schema = z.object({
  phone: z.string().regex(BD_PHONE, "Enter an 11 digit number starting with 01"),
  orderId: z.string().trim().regex(ORDER_ID_RE, "Order IDs look like FT-261109-0042"),
});
type Values = z.infer<typeof schema>;

export function TrackForm({ initialId = "" }: { initialId?: string }) {
  const [order, setOrder] = useState<TrackOut | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const { register, handleSubmit, control, formState: { errors } } = useForm<Values>({ resolver: zodResolver(schema), mode: "onTouched", defaultValues: { phone: "", orderId: initialId } });

  const onSubmit = handleSubmit(async (v) => {
    setLoading(true);
    setProblem(null);
    setOrder(null);
    try {
      setOrder(await fetchTracking(v.orderId, v.phone));
    } catch (error) {
      setProblem(
        error instanceof ApiError && error.code === "order_not_found"
          ? "We could not find an order with that phone number and order ID. Check both and try again."
          : (error as Error).message,
      );
    }
    setLoading(false);
  });

  return (
    <div className="space-y-6">
      <form onSubmit={onSubmit} noValidate className="grid gap-4 rounded-card border border-line bg-surface p-5 sm:grid-cols-[1fr_1fr_auto] sm:items-start">
        <Controller control={control} name="phone" render={({ field }) => (
          <PhoneInput label="Mobile number" required value={field.value} onChange={field.onChange} onBlur={field.onBlur} ref={field.ref} error={errors.phone?.message} />
        )} />
        <TextInput label="Order ID" required icon={Hash} placeholder="FT-261109-0042" error={errors.orderId?.message} {...register("orderId")} />
        <SubmitButton className="sm:mt-[1.65rem]" status={loading ? "loading" : "idle"} labels={{ idle: "Track order", loading: "Tracking…" }} />
      </form>
      {loading && <Skeleton className="h-56" />}
      {problem && (
        <div role="alert" className="flex items-start gap-3 rounded-card border border-danger/30 bg-danger-soft p-4 text-sm text-danger">
          <WarningCircle size="1.375rem" weight="duotone" aria-hidden="true" />
          <p>{problem}</p>
        </div>
      )}
      {order && <TrackResult order={order} />}
    </div>
  );
}
