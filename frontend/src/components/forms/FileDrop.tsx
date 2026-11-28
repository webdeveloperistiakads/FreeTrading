"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { CheckCircle, ImageSquare, X } from "@phosphor-icons/react";
import { Field, type FieldProps } from "./Field";

const OK = ["image/jpeg", "image/png", "image/webp"];
const size = (n: number) => (n < 1048576 ? `${Math.max(1, Math.round(n / 1024))} KB` : `${(n / 1048576).toFixed(1)} MB`);

/** Dashed dropzone, then a file row (thumbnail, name, size, Uploaded, remove). Validates type and size. */
export function FileDrop({ file, onChange, maxMB = 5, label, optional, required, hint, title = "Drop a photo here or browse", sub = "JPG, PNG or WEBP · up to 5 MB", browse = "Browse", accept = OK }: FieldProps & { file: File | null; onChange: (f: File | null) => void; maxMB?: number; title?: string; sub?: string; browse?: string; accept?: string[] }) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [err, setErr] = useState("");
  const [thumb, setThumb] = useState("");
  const [pct, setPct] = useState(0);
  const [phase, setPhase] = useState<"uploading" | "done">("done");
  const raf = useRef(0);
  const t0 = useRef(0);

  /** Phase 1 simulation: fast at the start, slower near the end, 1.8 to 3.6 s depending on size. The real upload replaces this later. */
  const run = useCallback((f: File) => {
    cancelAnimationFrame(raf.current);
    setPhase("uploading");
    setPct(0);
    t0.current = performance.now();
    const dur = Math.min(3600, 1800 + (f.size / 1048576) * 700);
    const tick = (now: number) => {
      const x = Math.min(1, (now - t0.current) / dur);
      setPct(Math.min(100, Math.round(100 * (1 - Math.pow(1 - x, 2.2)))));
      if (x < 1) raf.current = requestAnimationFrame(tick);
      else setPhase("done");
    };
    raf.current = requestAnimationFrame(tick);
  }, []);
  useEffect(() => () => cancelAnimationFrame(raf.current), []);
  useEffect(() => {
    if (!file) return setThumb("");
    const u = URL.createObjectURL(file);
    setThumb(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  const pick = (f?: File | null) => {
    if (!f) return;
    if (!accept.includes(f.type)) return setErr(accept.includes("image/webp") ? "Only JPG, PNG or WEBP photos" : "Only JPG or PNG photos");
    if (f.size > maxMB * 1048576) return setErr(`This file is ${size(f.size)}. The limit is ${maxMB} MB`);
    setErr("");
    onChange(f);
    run(f);
  };
  const clear = () => { cancelAnimationFrame(raf.current); onChange(null); setErr(""); setPhase("done"); if (input.current) input.current.value = ""; };
  return (
    <Field id={id} label={label} optional={optional} required={required} hint={hint} error={err}>
      {file ? (
        <div className="ff-up" data-phase={phase}>
          <div className="ff-up-main">
            <div className="ff-up-ring">
              <svg viewBox="0 0 56 56" aria-hidden="true"><circle className="ff-up-track" cx="28" cy="28" r="25" /><circle className="ff-up-prog" cx="28" cy="28" r="25" strokeDasharray={157.1} strokeDashoffset={157.1 * (1 - (phase === "done" ? 100 : pct) / 100)} /></svg>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {thumb ? <img src={thumb} alt="" /> : <span />}
              {phase === "done" && (
                <>
                  <span className="ff-up-ok"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 12.5l4 4 8-9" /></svg></span>
                  <span className="ff-up-burst" aria-hidden="true">{Array.from({ length: 8 }, (_, k) => <i key={k} style={{ "--a": `${k * 45}deg`, "--c": k % 2 ? "#22c55e" : "#f86b1b" } as React.CSSProperties} />)}</span>
                </>
              )}
            </div>
            <div className="ff-file-n">
              <b>{file.name}</b>
              <span data-done={phase === "done" || undefined}>
                {phase === "uploading" ? `Uploading… ${size((file.size * pct) / 100)} of ${size(file.size)}` : (<><CheckCircle size="0.85rem" weight="fill" className="mr-1 inline" aria-hidden="true" />Uploaded · {size(file.size)}</>)}
              </span>
            </div>
            <div className="ff-up-pct" aria-hidden="true"><b>{phase === "done" ? 100 : pct}</b><span>%</span></div>
            <button type="button" className="ff-trail ff-up-x" aria-label={phase === "uploading" ? "Cancel upload" : "Remove photo"} onClick={clear}><X size="1rem" /></button>
          </div>
          <div className="ff-up-bar" role="progressbar" aria-label={`Uploading ${file.name}`} aria-valuenow={phase === "done" ? 100 : pct} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${phase === "done" ? 100 : pct}%` }}><b /></i></div>
        </div>
      ) : (
        <button type="button" id={id} className="ff-drop" data-over={over || undefined} onClick={() => input.current?.click()} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]); }}>
          <span className="ff-drop-ico"><ImageSquare size="1.4rem" aria-hidden="true" /></span>
          <span><span className="ff-drop-t block">{title}</span><span className="ff-drop-s block">{sub}</span></span>
          <span className="ff-drop-btn">{browse}</span>
        </button>
      )}
      <input ref={input} type="file" accept={accept.join(",")} hidden onChange={(e) => pick(e.target.files?.[0])} />
    </Field>
  );
}
