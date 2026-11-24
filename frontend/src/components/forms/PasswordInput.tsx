"use client";

import { forwardRef, useState } from "react";
import { Eye, EyeSlash, Lock } from "@phosphor-icons/react";
import { TextInput, type TextInputProps } from "./TextInput";

const score = (v: string) => (v.length >= 8 ? 1 : 0) + (/[A-Z]/.test(v) && /[a-z]/.test(v) ? 1 : 0) + (/\d/.test(v) ? 1 : 0) + (/[^A-Za-z0-9]/.test(v) ? 1 : 0);
const tip = ["", "Too short. Use at least 8 characters.", "Fair. Mix upper and lower case letters.", "Good. Add a symbol to make it strong.", "Strong password."];

/** Lock icon, show/hide eye. showStrength adds the 4-bar meter (sign-up and create-password forms only). */
export const PasswordInput = forwardRef<HTMLInputElement, Omit<TextInputProps, "icon" | "trailing" | "type"> & { showStrength?: boolean; showLabel?: boolean }>(function PasswordInput({ showStrength, showLabel, hint, value, ...rest }, ref) {
  const [show, setShow] = useState(false);
  const lv = showStrength ? score(String(value ?? "")) : 0;
  return (
    <div className="grid gap-2">
      <TextInput
        ref={ref}
        {...rest}
        value={value}
        type={show ? "text" : "password"}
        icon={Lock}
        hint={showStrength && lv > 0 ? tip[lv] : hint}
        trailing={
          <button type="button" className="ff-trail" aria-label={show ? "Hide password" : "Show password"} aria-pressed={show} onClick={() => setShow((s) => !s)}>
            {showLabel ? <span className="px-1 text-[0.78rem] font-bold text-brand">{show ? "Hide" : "Show"}</span> : show ? <EyeSlash size="1.15rem" /> : <Eye size="1.15rem" />}
          </button>
        }
      />
      {showStrength && <div className="ff-strength" data-lv={lv} aria-hidden="true"><i /><i /><i /><i /></div>}
    </div>
  );
});
