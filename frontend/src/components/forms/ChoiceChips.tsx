"use client";

import { useId } from "react";
import type { Icon } from "@phosphor-icons/react";
import { Field, type FieldProps } from "./Field";

export interface Choice { value: string; label: string; icon?: Icon }

/** Pills for 6 or fewer options. Single = radiogroup (arrow keys move), multi = checkboxes. */
export function ChoiceChips({ options, value, onChange, multiple, label, required, optional, hint, error, asideAction }: FieldProps & { options: Choice[]; value: string | string[]; onChange: (v: string | string[]) => void; multiple?: boolean }) {
  const id = useId();
  const sel = Array.isArray(value) ? value : value ? [value] : [];
  const toggle = (v: string) => (multiple ? onChange(sel.includes(v) ? sel.filter((x) => x !== v) : [...sel, v]) : onChange(v));
  const move = (e: React.KeyboardEvent, i: number) => {
    if (multiple || !["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(e.key)) return;
    e.preventDefault();
    const n = (i + (e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : options.length - 1)) % options.length;
    onChange(options[n]!.value);
    (e.currentTarget.parentElement?.children[n] as HTMLElement | undefined)?.focus();
  };
  return (
    <Field id={id} label={label} required={required} optional={optional} hint={hint} error={error} asideAction={asideAction}>
      <div className="ff-chips" role={multiple ? "group" : "radiogroup"} aria-label={label} data-bad={error ? "true" : undefined} aria-invalid={error ? true : undefined} id={id}>
        {options.map((o, i) => {
          const on = sel.includes(o.value);
          return (
            <button key={o.value} type="button" role={multiple ? "checkbox" : "radio"} aria-checked={on} tabIndex={multiple || on || (!sel.length && i === 0) ? 0 : -1} className="ff-chip" onClick={() => toggle(o.value)} onKeyDown={(e) => move(e, i)}>
              {o.icon && <o.icon size="1.05rem" aria-hidden="true" />}{o.label}
            </button>
          );
        })}
      </div>
    </Field>
  );
}
