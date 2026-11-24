"use client";

import { useId } from "react";
import { DropdownSelect } from "@/components/ui/dropdown";
import { Field, type FieldProps } from "./Field";

type Opts = React.ComponentProps<typeof DropdownSelect>["options"];

/** Our Dropdown master system, with the same field look and Field wrapper as the other controls. */
export function Select({ label, required, optional, hint, error, asideAction, value, onValueChange, options, placeholder, id }: FieldProps & { value: string; onValueChange: (v: string) => void; options: Opts; placeholder?: string; id?: string }) {
  const auto = useId();
  const fid = id ?? auto;
  return (
    <Field id={fid} label={label} required={required} optional={optional} hint={hint} error={error} asideAction={asideAction}>
      <DropdownSelect variant="field" width="trigger" value={value} onValueChange={onValueChange} options={options} placeholder={placeholder ?? label ?? "Select"} aria-label={label ?? placeholder ?? "Select"} />
    </Field>
  );
}
