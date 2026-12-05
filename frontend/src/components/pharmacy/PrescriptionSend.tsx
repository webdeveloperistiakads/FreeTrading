"use client";

import { useState } from "react";
import { Controller } from "react-hook-form";
import { z } from "zod";
import { PaperPlaneTilt, User } from "@phosphor-icons/react";
import { FormActions, SubmitButton, TextArea, TextInput, useFormKit } from "@/components/forms";
import { sendPrescription } from "@/lib/api/pharmacy";
import { useAuthStore } from "@/lib/auth/store";

const schema = z.object({
  patient: z.string().trim().min(2, "Write the patient's name").max(120, "That name is too long"),
  notes: z.string().max(500, "Keep it under 500 characters"),
});

/** The step after the pages are uploaded: whose prescription it is, then it goes to the pharmacist. */
export function PrescriptionSend({ keys, onSent }: { keys: string[]; onSent: () => void }) {
  const user = useAuthStore((s) => s.user);
  const [problem, setProblem] = useState("");
  const { form, status, submit, ok, err } = useFormKit(schema, {
    defaultValues: { patient: user?.name ?? "", notes: "" },
    delay: 0,
    onSubmit: async (v) => {
      setProblem("");
      try {
        await sendPrescription({ file_key: keys[0]!, extra_file_keys: keys.slice(1), patient_name: v.patient, notes: v.notes });
      } catch (e) {
        setProblem(e instanceof Error ? e.message : "The prescription could not be sent. Please try again.");
        throw e;
      }
      onSent();
    },
  });
  // at checkout this sits in a pop-up over the order form: the submit must not travel up to it
  return (
    <form onSubmit={(e) => { e.stopPropagation(); void submit(e); }} noValidate className="mt-4 grid gap-4 text-left">
      <TextInput label="Patient name" required icon={User} hint="The name written on the prescription" error={err("patient")} valid={ok("patient")} {...form.register("patient")} />
      <Controller control={form.control} name="notes" render={({ field }) => (
        <TextArea label="Note for the pharmacist" optional maxLength={500} placeholder="For example: 2 strips of each" value={field.value} onChange={field.onChange} onBlur={field.onBlur} ref={field.ref} error={err("notes")} />
      )} />
      {problem && <p role="alert" className="text-sm font-semibold text-error">{problem}</p>}
      <FormActions note="Only you and our pharmacists can see your prescription.">
        <SubmitButton status={status} labels={{ idle: "Send to pharmacist", loading: "Sending", success: "Sent" }} icon={<PaperPlaneTilt size="1.15rem" weight="bold" />} />
      </FormActions>
    </form>
  );
}
