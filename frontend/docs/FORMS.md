# Forms

> **Every form in Freya Trading must be built only from `components/forms`. Do not style inputs, buttons or checkboxes by hand. If a new control is needed, add it to the kit first, following the same tokens, states and motion.**

Tokens (`--f-*`, `--brand-2`, `--brand-3`) live in `src/app/globals.css` for Light and Dark. Styles live in `src/components/forms/forms.css`. Shared zod rules live in `src/lib/validation.ts`.

## Build a form

```tsx
"use client";
import { Controller } from "react-hook-form";
import { z } from "zod";
import { PaperPlaneTilt, User } from "@phosphor-icons/react";
import { FormActions, FormCard, FormGrid, FormSuccess, PhoneInput, SubmitButton, TextInput, useFormKit } from "@/components/forms";
import { bdPhone, name } from "@/lib/validation";

const schema = z.object({ name: name(), phone: bdPhone() });

export function Example() {
  const { form, status, done, submit, ok, err } = useFormKit(schema, { defaultValues: { name: "", phone: "" } });
  if (done) return <FormSuccess title="Done" message="Thanks, we will call you." />;
  return (
    <FormCard title="Call me back">
      <form onSubmit={submit} noValidate>
        <FormGrid>
          <TextInput label="Full name" required icon={User} error={err("name")} valid={ok("name")} {...form.register("name")} />
          <Controller control={form.control} name="phone" render={({ field }) => (
            <PhoneInput label="Phone number" required value={field.value} onChange={field.onChange} onBlur={field.onBlur} error={err("phone")} valid={ok("phone")} />
          )} />
        </FormGrid>
        <FormActions note="Your details are private."><SubmitButton status={status} labels={{ idle: "Send", loading: "Sending…", success: "Sent" }} icon={<PaperPlaneTilt />} /></FormActions>
      </form>
    </FormCard>
  );
}
```

Rules of thumb: validate on blur then on change (the hook does this); use `ChoiceChips` for 6 or fewer options and `Select` for more; never disable the submit button to show errors, show them; the button locks itself while sending.
