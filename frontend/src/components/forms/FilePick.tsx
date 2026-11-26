"use client";

import { useId, useRef, useState } from "react";
import { CheckCircle, FileArrowUp } from "@phosphor-icons/react";
import { Field, type FieldProps } from "./Field";

/**
 * Pick one file (photo or PDF) in the same dashed box as FileDrop. It checks type and size, then
 * hands the file to the caller, which does the real upload; `busy` and `done` show that state.
 */
export function FilePick({ label, required, optional, hint, error, accept, maxMB, file, busy, done, onPick }: FieldProps & {
  accept: string[];
  maxMB: number;
  /** Name of the chosen or saved file, "" when there is none. */
  file: string;
  busy?: boolean;
  done?: boolean;
  onPick: (file: File) => void;
}) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [problem, setProblem] = useState("");
  const pick = (f?: File | null) => {
    if (!f) return;
    if (!accept.includes(f.type)) return setProblem("That kind of file is not accepted");
    if (f.size > maxMB * 1048576) return setProblem(`The limit is ${maxMB} MB`);
    setProblem("");
    onPick(f);
  };
  return (
    <Field id={id} label={label} required={required} optional={optional} hint={hint} error={problem || error}>
      <button type="button" id={id} className="ff-drop" disabled={busy} aria-busy={busy} onClick={() => input.current?.click()} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files[0]); }}>
        <span className="ff-drop-ico">{done ? <CheckCircle size="1.4rem" weight="fill" className="text-success" aria-hidden="true" /> : <FileArrowUp size="1.4rem" aria-hidden="true" />}</span>
        <span>
          <span className="ff-drop-t block">{busy ? "Uploading…" : file || "Drop a file here or browse"}</span>
          <span className="ff-drop-s block">{done ? "Uploaded" : `Up to ${maxMB} MB`}</span>
        </span>
        <span className="ff-drop-btn">{file ? "Replace" : "Browse"}</span>
      </button>
      <input ref={input} type="file" accept={accept.join(",")} hidden onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
    </Field>
  );
}
