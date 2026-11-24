"use client";

import { ShieldCheck } from "@phosphor-icons/react";
import "./forms.css";

/** Footer row with a dashed divider: privacy note on the left, the submit button on the right. */
export function FormActions({ note, children }: { note?: string; children: React.ReactNode }) {
  return (
    <div className="ff-actions">
      {note ? <p className="ff-note"><ShieldCheck size="1.15rem" weight="fill" aria-hidden="true" />{note}</p> : <span />}
      {children}
    </div>
  );
}
