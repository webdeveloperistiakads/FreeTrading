"use client";

import { forwardRef, useCallback, useEffect, useId, useRef, useState } from "react";
import type { Icon } from "@phosphor-icons/react";
import { Field, describedBy, useShake, type FieldProps } from "./Field";

export interface TextAreaProps extends FieldProps, Omit<React.TextareaHTMLAttributes<HTMLTextAreaElement>, "maxLength"> {
  icon?: Icon;
  maxLength?: number;
}

/** Auto-grows up to 16rem; the counter sits inside the bottom-right corner. */
export const TextArea = forwardRef<HTMLTextAreaElement, TextAreaProps>(function TextArea(
  { label, required, optional, hint, error, asideAction, icon: Ico, maxLength = 1000, id, className, onChange, onInput, value, defaultValue, ...rest },
  ref,
) {
  const auto = useId();
  const fid = id ?? auto;
  const shake = useShake(error);
  const el = useRef<HTMLTextAreaElement | null>(null);
  const [len, setLen] = useState(String(value ?? defaultValue ?? "").length);
  const grow = useCallback(() => {
    const t = el.current;
    if (!t) return;
    t.style.height = "auto";
    t.style.height = `${Math.min(t.scrollHeight, 256)}px`;
  }, []);
  useEffect(() => { if (value !== undefined) setLen(String(value).length); grow(); }, [value, grow]);
  const lv = len >= maxLength ? "max" : len >= maxLength * 0.9 ? "warn" : undefined;
  return (
    <Field id={fid} label={label} required={required} optional={optional} hint={hint} error={error} asideAction={asideAction} className={className}>
      <div className={`ff-box ta ${shake ? "ff-shake" : ""}`} data-bad={error ? "true" : undefined}>
        {Ico && <span className="ff-ico"><Ico size="1.15rem" aria-hidden="true" /></span>}
        <textarea
          ref={(n) => { el.current = n; if (typeof ref === "function") ref(n); else if (ref) ref.current = n; }}
          id={fid}
          className="ff-textarea"
          rows={3}
          maxLength={maxLength}
          value={value}
          defaultValue={defaultValue}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy(fid, error, hint)}
          aria-required={required || undefined}
          onChange={(e) => { setLen(e.target.value.length); onChange?.(e); }}
          onInput={(e) => { grow(); onInput?.(e); }}
          {...rest}
        />
        <span className="ff-count" data-lv={lv} aria-hidden="true"><b>{len}</b> / {maxLength}</span>
      </div>
    </Field>
  );
});
