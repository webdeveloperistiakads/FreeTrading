"use client";

import { forwardRef } from "react";
import { TextInput, type TextInputProps } from "./TextInput";

const Flag = () => (
  <svg width="18" height="12" viewBox="0 0 18 12" aria-hidden="true" style={{ borderRadius: 2, flex: "none" }}>
    <rect width="18" height="12" fill="#006a4e" />
    <circle cx="8" cy="6" r="3.4" fill="#f42a41" />
  </svg>
);

/** 01712 345 678 as you type. value and onChange use digits only. */
export const fmtPhone = (d: string) => [d.slice(0, 5), d.slice(5, 8), d.slice(8, 11)].filter(Boolean).join(" ");

export const PhoneInput = forwardRef<HTMLInputElement, Omit<TextInputProps, "value" | "onChange" | "prefix" | "icon"> & { value: string; onChange: (digits: string) => void }>(function PhoneInput({ value, onChange, ...rest }, ref) {
  return (
    <TextInput
      ref={ref}
      {...rest}
      value={fmtPhone(value)}
      onChange={(e) => onChange(e.target.value.replace(/\D/g, "").slice(0, 11))}
      inputMode="tel"
      autoComplete="tel-national"
      placeholder="01712 345 678"
      prefix={<span className="ff-prefix"><Flag />+880</span>}
    />
  );
});
