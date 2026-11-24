"use client";

import { forwardRef, useId } from "react";
import type { Icon } from "@phosphor-icons/react";
import { Check } from "@phosphor-icons/react";
import { Field, describedBy, useShake, type FieldProps } from "./Field";

export interface TextInputProps extends FieldProps, Omit<React.InputHTMLAttributes<HTMLInputElement>, "prefix"> {
  icon?: Icon;
  /** Replaces the icon (for example the +880 chip). */
  prefix?: React.ReactNode;
  /** Button or badge on the right, before the status bubble. */
  trailing?: React.ReactNode;
  /** Shows the green check bubble. */
  valid?: boolean;
}

export const TextInput = forwardRef<HTMLInputElement, TextInputProps>(function TextInput(
  { label, required, optional, hint, error, asideAction, icon: Ico, prefix, trailing, valid, id, className, disabled, readOnly, ...rest },
  ref,
) {
  const auto = useId();
  const fid = id ?? auto;
  const shake = useShake(error);
  return (
    <Field id={fid} label={label} required={required} optional={optional} hint={hint} error={error} asideAction={asideAction} className={className}>
      <div className={`ff-box ${shake ? "ff-shake" : ""}`} data-bad={error ? "true" : undefined} data-valid={!error && valid ? "true" : undefined} data-disabled={disabled || undefined} data-readonly={readOnly || undefined}>
        {prefix ?? (Ico && <span className="ff-ico"><Ico size="1.15rem" aria-hidden="true" /></span>)}
        <input ref={ref} id={fid} className="ff-input" disabled={disabled} readOnly={readOnly} aria-invalid={error ? true : undefined} aria-describedby={describedBy(fid, error, hint)} aria-required={required || undefined} {...rest} />
        {trailing}
        <span className="ff-bubble" data-on={error ? "bad" : valid ? "ok" : undefined} aria-hidden="true">{error ? "!" : <Check size="0.8rem" weight="bold" />}</span>
      </div>
    </Field>
  );
});
