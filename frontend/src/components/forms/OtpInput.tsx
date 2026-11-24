"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Field, describedBy, type FieldProps } from "./Field";

/** Six boxes: auto-advance, backspace goes back, paste fills all. Optional "sent to" line and resend countdown. */
export function OtpInput({ value, onChange, length = 6, label, error, hint, required, sentTo, onResend, resendFrom = 60, asideAction, resendLabel, resendNow = "Resend code" }: FieldProps & { value: string; onChange: (v: string) => void; length?: number; sentTo?: string; onResend?: () => void; resendFrom?: number; resendLabel?: (secs: number) => string; resendNow?: string }) {
  const id = useId();
  const refs = useRef<(HTMLInputElement | null)[]>([]);
  const [left, setLeft] = useState(resendFrom);
  useEffect(() => {
    if (left <= 0) return;
    const t = setTimeout(() => setLeft((l) => l - 1), 1000);
    return () => clearTimeout(t);
  }, [left]);
  const digits = value.padEnd(length, " ").slice(0, length).split("");
  const set = (i: number, d: string) => {
    const arr = digits.map((x) => (x === " " ? "" : x));
    arr[i] = d;
    onChange(arr.join("").slice(0, length));
  };
  const mm = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
  return (
    <Field id={id} label={label} required={required} hint={error ? undefined : hint} error={error} asideAction={asideAction}>
      <div className="ff-otp" role="group" aria-label={label ?? "Code"} data-bad={error ? "true" : undefined} aria-describedby={describedBy(id, error, hint)}>
        {digits.map((d, i) => (
          <span key={i} className="ff-otp-cell">
          <input
            ref={(n) => { refs.current[i] = n; }}
            id={i === 0 ? id : undefined}
            value={d === " " ? "" : d}
            data-filled={d !== " " || undefined}
            inputMode="numeric"
            autoComplete={i === 0 ? "one-time-code" : "off"}
            aria-label={`Digit ${i + 1}`}
            aria-invalid={error ? true : undefined}
            onChange={(e) => {
              const v = e.target.value.replace(/\D/g, "");
              if (!v) return set(i, "");
              if (v.length > 1) { onChange(v.slice(0, length)); refs.current[Math.min(v.length, length) - 1]?.focus(); return; }
              set(i, v);
              refs.current[i + 1]?.focus();
            }}
            onKeyDown={(e) => { if (e.key === "Backspace" && d === " " && i > 0) { set(i - 1, ""); refs.current[i - 1]?.focus(); } }}
            onPaste={(e) => { e.preventDefault(); const v = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, length); onChange(v); refs.current[Math.min(v.length, length - 1)]?.focus(); }}
            onFocus={(e) => e.target.select()}
          />
          </span>
        ))}
      </div>
      {(sentTo || onResend) && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-[0.78rem] text-muted">
          <span>{sentTo}</span>
          {left > 0 ? <span className="tabular-nums">{resendLabel ? resendLabel(left) : `Resend in ${mm}`}</span> : <button type="button" className="font-bold text-brand hover:underline" onClick={() => { setLeft(resendFrom); onResend?.(); }}>{resendNow}</button>}
        </div>
      )}
    </Field>
  );
}
