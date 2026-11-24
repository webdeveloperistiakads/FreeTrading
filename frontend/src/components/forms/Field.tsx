"use client";

import { useEffect, useState } from "react";
import { WarningCircle } from "@phosphor-icons/react";
import "./forms.css";

export interface FieldProps {
  label?: string;
  required?: boolean;
  optional?: boolean;
  hint?: string;
  error?: string;
  /** Link or button on the right of the label row, for example "Forgot?". */
  asideAction?: React.ReactNode;
}

/** The wrapper every control uses: label, required dot / Optional pill, hint, error (role=alert). */
export function Field({ label, required, optional, hint, error, asideAction, id, children, className }: FieldProps & { id: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={`ff-field ${className ?? ""}`} data-bad={error ? "true" : undefined}>
      {(label || asideAction) && (
        <div className="ff-label-row">
          {label ? (
            <label className="ff-label" htmlFor={id}>
              {label}
              {required && <i className="ff-req" aria-hidden="true" />}
              {optional && <span className="ff-opt">Optional</span>}
            </label>
          ) : <span />}
          {asideAction}
        </div>
      )}
      {children}
      {error ? (
        <p id={`${id}-err`} role="alert" className="ff-err"><WarningCircle size="0.95rem" weight="fill" aria-hidden="true" />{error}</p>
      ) : hint ? (
        <p id={`${id}-hint`} className="ff-msg">{hint}</p>
      ) : null}
    </div>
  );
}

/** Wiring for aria-describedby so each control points at its hint or error. */
export const describedBy = (id: string, error?: string, hint?: string) => (error ? `${id}-err` : hint ? `${id}-hint` : undefined);

/** True for 450 ms after an error appears (drives the one-time shake). */
export function useShake(error?: string) {
  const [on, setOn] = useState(false);
  useEffect(() => {
    if (!error) return;
    setOn(true);
    const t = setTimeout(() => setOn(false), 460);
    return () => clearTimeout(t);
  }, [error]);
  return on;
}
