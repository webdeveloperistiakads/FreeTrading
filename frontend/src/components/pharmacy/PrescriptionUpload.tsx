"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Check, UploadSimple, X } from "@phosphor-icons/react";
import { Button, FormSuccess } from "@/components/forms";
import { uploadPrescription } from "@/lib/uploadPrescription";
import { isLoggedIn, requireAuth } from "@/lib/auth/gate";
import { Link } from "@/lib/view-transitions";
import { PrescriptionSend } from "./PrescriptionSend";
import { usePrescription } from "@/store/prescription";
import "./prescription-upload.css";

const OK_TYPES = ["image/jpeg", "image/png", "application/pdf"];
const MAX = 10 * 1024 * 1024;
const MAX_FILES = 5;
const R = 26;
const CIRC = 2 * Math.PI * R;

type Row = { id: string; file: File; status: "uploading" | "done" | "error" | "failed"; progress: number; error?: string; thumb?: string; key?: string; t0: number };

const fmt = (n: number) => (n < 1024 * 1024 ? `${Math.max(1, Math.round(n / 1024))} KB` : `${(n / 1024 / 1024).toFixed(1)} MB`);
let seq = 0;

/**
 * Prescription upload: idle box, drag-over, uploading (ring, bar and number show the same 0 to 100 value), done and error.
 * Several pages (max 5), each with its own progress. mode "send" also shows the 3-step row; mode "attach" is the checkout version.
 */
export function PrescriptionUpload({ mode = "send", onSent, id }: { mode?: "send" | "attach"; onSent?: () => void; id?: string }) {
  const input = useRef<HTMLInputElement>(null);
  const root = useRef<HTMLDivElement>(null);
  const replaceId = useRef<string | null>(null);
  const ctrls = useRef(new Map<string, AbortController>());
  const urls = useRef(new Set<string>());
  const [rows, setRows] = useState<Row[]>([]);
  const [over, setOver] = useState(false);
  const [live, setLive] = useState("");
  const [sent, setSent] = useState(false);
  const setPages = usePrescription((s) => s.setPages);
  const rowsRef = useRef<Row[]>([]);
  rowsRef.current = rows;

  const patch = useCallback((rid: string, p: Partial<Row>) => setRows((rs) => rs.map((r) => (r.id === rid ? { ...r, ...p } : r))), []);

  const start = useCallback((row: Row) => {
    const c = new AbortController();
    ctrls.current.set(row.id, c);
    let last = 0;
    uploadPrescription(row.file, (p) => {
      patch(row.id, { progress: p });
      const step = Math.floor(p / 25);
      if (step > last && step < 4) setLive(`Uploading ${step * 25}%`);
      last = Math.max(last, step);
    }, c.signal)
      .then((key) => { patch(row.id, { status: "done", progress: 100, key }); setLive("Upload complete"); })
      .catch((e: unknown) => { if ((e as { name?: string })?.name !== "AbortError") patch(row.id, { status: "failed" }); })
      .finally(() => ctrls.current.delete(row.id));
  }, [patch]);

  const remove = useCallback((rid: string) => {
    ctrls.current.get(rid)?.abort();
    setRows((rs) => {
      const r = rs.find((x) => x.id === rid);
      if (r?.thumb) { URL.revokeObjectURL(r.thumb); urls.current.delete(r.thumb); }
      return rs.filter((x) => x.id !== rid);
    });
  }, []);

  const add = useCallback((list: FileList | File[] | null | undefined) => {
    const files = Array.from(list ?? []);
    if (!files.length) return;
    // a prescription is private: it belongs to an account
    if (!requireAuth({ type: "prescription" })) return;
    const replacing = replaceId.current;
    replaceId.current = null;
    const fresh: Row[] = [];
    let room = MAX_FILES - rowsRef.current.length + (replacing ? 1 : 0);
    for (const f of files) {
      if (room <= 0) break;
      room--;
      const bad = !OK_TYPES.includes(f.type) ? "Only JPG, PNG or PDF files" : f.size > MAX ? `This file is ${fmt(f.size)}. The limit is 10 MB` : "";
      const thumb = !bad && f.type.startsWith("image/") ? URL.createObjectURL(f) : undefined;
      if (thumb) urls.current.add(thumb);
      fresh.push({ id: `pu${++seq}`, file: f, status: bad ? "error" : "uploading", progress: 0, error: bad || undefined, thumb, t0: performance.now() });
    }
    if (replacing) remove(replacing);
    setRows((rs) => [...rs, ...fresh]);
    fresh.filter((r) => r.status === "uploading").forEach(start);
  }, [remove, start]);

  const pickFile = (replace?: string) => {
    if (!requireAuth({ type: "prescription" })) return;
    replaceId.current = replace ?? null;
    if (input.current) input.current.value = "";
    input.current?.click();
  };

  // tell the rest of the app which pages are uploaded
  useEffect(() => {
    const done = rows.filter((r) => r.status === "done");
    setPages(done.map((r) => ({ id: r.id, name: r.file.name, size: r.file.size })));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows]);

  // the home page's "Upload prescription" button lands on #prescription: scroll here and open the picker
  useEffect(() => {
    if (mode !== "send") return;
    const go = () => {
      if (location.hash !== "#prescription") return;
      root.current?.closest("#prescription")?.scrollIntoView({ behavior: "smooth", block: "center" });
      if (isLoggedIn() && (navigator as Navigator & { userActivation?: { isActive: boolean } }).userActivation?.isActive && !rowsRef.current.length) pickFile();
    };
    go();
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, [mode]);

  useEffect(() => {
    const c = ctrls.current, u = urls.current;
    return () => { c.forEach((x) => x.abort()); u.forEach((x) => URL.revokeObjectURL(x)); };
  }, []);

  const drop = (e: React.DragEvent) => { e.preventDefault(); setOver(false); add(e.dataTransfer.files); };
  const dragProps = { onDragOver: (e: React.DragEvent) => { e.preventDefault(); setOver(true); }, onDragLeave: () => setOver(false), onDrop: drop };

  const anyUploading = rows.some((r) => r.status === "uploading");
  const anyDone = rows.some((r) => r.status === "done");
  const step1: "idle" | "active" | "done" = sent || (anyDone && !anyUploading) ? "done" : anyUploading ? "active" : "idle";
  const keys = rows.flatMap((r) => (r.status === "done" && r.key ? [r.key] : []));
  const again = () => { rows.forEach((r) => remove(r.id)); setSent(false); };

  if (sent) {
    return (
      <div id={id} ref={root} className="pu">
        <FormSuccess title="Prescription sent" message="A pharmacist will check it and send you an SMS. After approval you can order your medicine.">
          <Button onClick={again}>Upload another</Button>
          <Link href="/account/prescriptions" className="ff-btn ff-btn-primary">My prescriptions</Link>
        </FormSuccess>
      </div>
    );
  }

  return (
    <div id={id} ref={root} className="pu" {...(rows.length ? dragProps : {})}>
      <input ref={input} type="file" multiple={rows.length < MAX_FILES - 1} accept="image/jpeg,image/png,application/pdf" className="sr-only" tabIndex={-1} aria-label="Prescription file" onChange={(e) => add(e.target.files)} />
      <div className="sr-only" aria-live="polite" role="status">{live}</div>

      {rows.length === 0 && (
        <div role="button" tabIndex={0} className="pu-idle" data-over={over || undefined} aria-label="Upload photo or PDF of your prescription" onClick={() => pickFile()} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pickFile(); } }} {...dragProps}>
          <span className="pu-tile"><UploadSimple size="1.625rem" aria-hidden="true" className="pu-arrow" /></span>
          <span className="pu-idle-text"><b>{over ? "Upload photo or PDF — drop it here" : "Upload photo or PDF"}</b><small>JPG, PNG or PDF · up to 10 MB</small></span>
          <span className="pu-browse">Browse files</span>
        </div>
      )}

      {rows.map((r, i) => {
        const p = Math.min(100, r.progress);
        const shown = Math.round(p);
        const elapsed = (performance.now() - r.t0) / 1000;
        const left = p > 4 ? Math.max(1, Math.ceil((elapsed * (100 - p)) / p)) : null;
        const isImg = r.file.type.startsWith("image/");
        const bad = r.status === "error";
        const failed = r.status === "failed";
        const last = i === rows.length - 1;
        return (
          <div key={r.id} className="pu-row" data-status={r.status} data-over={over || undefined}>
            <div className="pu-main">
              <div className="pu-ring" aria-hidden="true">
                <svg viewBox="0 0 56 56">
                  <circle className="pu-track" cx="28" cy="28" r={R} />
                  <circle className="pu-prog" cx="28" cy="28" r={R} strokeDasharray={CIRC} strokeDashoffset={r.status === "done" || bad ? 0 : CIRC * (1 - p / 100)} />
                </svg>
                {r.status === "uploading" || failed ? (
                  r.thumb ? <span className="pu-thumb" style={{ backgroundImage: `url(${r.thumb})` }} /> : <span className="pu-pdf">{isImg ? "IMG" : "PDF"}</span>
                ) : r.status === "done" ? (
                  <>
                    <span className="pu-okdot"><svg viewBox="0 0 56 56"><path className="pu-check" d="M18 29l7 7 13-15" pathLength={1} /></svg></span>
                    <span className="pu-burst">{Array.from({ length: 10 }, (_, k) => <i key={k} style={{ "--a": `${k * 36}deg`, "--c": k % 2 ? "#22c55e" : "#f86b1b" } as React.CSSProperties} />)}</span>
                  </>
                ) : (
                  <span className="pu-bang">!</span>
                )}
              </div>
              <div className="pu-info">
                <b className="pu-name">{r.file.name}</b>
                <small className="pu-status">
                  {r.status === "uploading" && `Uploading… ${fmt((r.file.size * p) / 100)} of ${fmt(r.file.size)}${left ? ` · ${left}s left` : ""}`}
                  {r.status === "done" && `${fmt(r.file.size)} uploaded`}
                  {bad && r.error}
                  {failed && "Upload failed. Check your connection."}
                </small>
              </div>
              {(r.status === "uploading" || r.status === "done" || failed) && !bad && (
                <div className="pu-pct" aria-hidden="true"><b>{r.status === "done" ? 100 : shown}</b><span>%</span></div>
              )}
              <button type="button" className="pu-x" aria-label={r.status === "uploading" ? "Cancel upload" : "Remove file"} onClick={() => remove(r.id)}><X size="1rem" weight="bold" aria-hidden="true" /></button>
            </div>
            {!bad && (
              <div className="pu-bar" role="progressbar" aria-label={`Uploading ${r.file.name}`} aria-valuenow={r.status === "done" ? 100 : shown} aria-valuemin={0} aria-valuemax={100}>
                <i style={{ width: `${r.status === "done" ? 100 : p}%` }}><b /></i>
              </div>
            )}
            {(r.status === "done" || bad || failed) && (
              <div className="pu-actions">
                {r.status === "done" && last && rows.length < MAX_FILES && <button type="button" className="pu-btn pu-btn-primary" onClick={() => pickFile()}>Add another page</button>}
                {r.status === "done" && <button type="button" className="pu-btn" onClick={() => pickFile(r.id)}>Replace</button>}
                {bad && <button type="button" className="pu-btn pu-btn-primary" onClick={() => pickFile(r.id)}>Choose another file</button>}
                {failed && <button type="button" className="pu-btn pu-btn-primary" onClick={() => { const row = { ...r, status: "uploading" as const, progress: 0, t0: performance.now() }; patch(r.id, { status: "uploading", progress: 0, t0: row.t0 }); start(row); }}>Try again</button>}
              </div>
            )}
          </div>
        );
      })}

      {keys.length > 0 && !anyUploading && <PrescriptionSend keys={keys} onSent={() => { setSent(true); onSent?.(); }} />}

      {mode === "send" && (
        <ol className="pu-steps" aria-label="Steps">
          <li data-s={step1}>
            <span className="pu-dot">{step1 === "done" ? <Check size="0.75rem" weight="bold" aria-hidden="true" /> : "1"}</span>Upload
          </li>
          <li className="pu-line" aria-hidden="true" data-fill={anyDone && !anyUploading || undefined}><i /></li>
          <li data-s={step1 === "done" ? "active" : "idle"}><span className="pu-dot">2</span>Pharmacist checks</li>
          <li className="pu-line" aria-hidden="true"><i /></li>
          <li data-s="idle"><span className="pu-dot">3</span>You order</li>
        </ol>
      )}
    </div>
  );
}
