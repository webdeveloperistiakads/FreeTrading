"use client";

import { useCallback, useState } from "react";
import { useForm, type DefaultValues, type FieldValues, type Path } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { ZodType, ZodTypeDef } from "zod";
import type { FormStatus } from "./SubmitButton";

function focusFirstError() {
  requestAnimationFrame(() => {
    const bad = document.querySelector<HTMLElement>('[aria-invalid="true"]');
    bad?.scrollIntoView({ block: "center", behavior: "smooth" });
    bad?.focus({ preventScroll: true });
  });
}

/**
 * react-hook-form wired for the kit: validate on blur then on change, zod schema, a submit status for the button
 * (idle, loading, success) and focus on the first invalid field. Phase 1 simulates a 1.2 s request.
 */
export function useFormKit<T extends FieldValues>(schema: ZodType<T, ZodTypeDef, unknown>, opts: { defaultValues: DefaultValues<T>; onSubmit?: (v: T) => Promise<void> | void; delay?: number }) {
  const form = useForm<T>({ resolver: zodResolver(schema), mode: "onTouched", defaultValues: opts.defaultValues });
  const [status, setStatus] = useState<FormStatus>("idle");
  const [done, setDone] = useState(false);

  const submit = form.handleSubmit(
    async (v) => {
      setStatus("loading");
      await new Promise((r) => setTimeout(r, opts.delay ?? 1200));
      try {
        await opts.onSubmit?.(v);
      } catch {
        setStatus("error");
        focusFirstError();
        return;
      }
      setStatus("success");
      setTimeout(() => { setDone(true); setStatus("idle"); }, 900);
    },
    () => {
      setStatus("error");
      focusFirstError();
    },
  );

  /** Green check bubble: touched, no error, not empty. */
  const ok = useCallback(
    (n: Path<T>) => Boolean((form.formState.touchedFields as Record<string, unknown>)[n]) && !form.formState.errors[n] && Boolean(form.watch(n)),
    [form],
  );
  const err = (n: Path<T>) => (form.formState.errors[n]?.message as string | undefined) || undefined;
  const reset = () => { form.reset(); setDone(false); setStatus("idle"); };

  return { form, status, done, submit, ok, err, reset };
}
