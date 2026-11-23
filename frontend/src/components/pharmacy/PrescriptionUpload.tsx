"use client";

import { useRef, useState } from "react";
import { Check, FileText, UploadSimple, X } from "@/components/ui/icons";
import { CapsuleSpinner } from "@/components/loading/CapsuleSpinner";
import { useToast } from "@/components/ui/overlays";
import "./pharmacy.css";

const OK_TYPES = ["image/jpeg", "image/png", "application/pdf"];
const MAX = 10 * 1024 * 1024;

const size = (n: number) => (n > 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);

/**
 * Prescription dropzone. Click or drag a JPG, PNG or PDF (up to 10 MB).
 *  mode "send":   shows the file and a "Send to pharmacist" button (the /medicine page).
 *  mode "attach": uploads at once and reports the file through onChange (checkout, where the prescription is required).
 */
export function PrescriptionUpload({ mode = "send", onChange, id }: { mode?: "send" | "attach"; onChange?: (file: File | null) => void; id?: string }) {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [over, setOver] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [uploaded, setUploaded] = useState(false);
  const push = useToast((s) => s.push);

  const pick = async (f: File | undefined) => {
    setError("");
    if (!f) return;
    if (!OK_TYPES.includes(f.type)) return setError("Please choose a JPG, PNG or PDF file.");
    if (f.size > MAX) return setError("That file is larger than 10 MB. Please choose a smaller one.");
    setFile(f);
    setUploaded(false);
    if (mode === "attach") {
      setBusy(true);
      await new Promise((r) => setTimeout(r, 900)); // mock upload
      setBusy(false);
      setUploaded(true);
      onChange?.(f);
    }
  };
  const clear = () => {
    setFile(null);
    setUploaded(false);
    setError("");
    if (input.current) input.current.value = "";
    onChange?.(null);
  };
  const send = async () => {
    setBusy(true);
    await new Promise((r) => setTimeout(r, 900));
    setBusy(false);
    push("Prescription sent. A pharmacist will call you soon.");
    clear();
  };

  return (
    <div id={id}>
      <input ref={input} type="file" accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf" className="sr-only" tabIndex={-1} aria-label="Prescription file" onChange={(e) => void pick(e.target.files?.[0])} />
      {!file ? (
        <button
          type="button"
          className="dz"
          data-over={over}
          onClick={() => input.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); void pick(e.dataTransfer.files?.[0]); }}
        >
          <span className="t"><UploadSimple size={22} aria-hidden="true" /></span>
          <span><b>Upload photo or PDF</b><small>JPG, PNG or PDF · up to 10 MB</small></span>
        </button>
      ) : (
        <div>
          <div className="dz-file">
            <span className="t"><FileText size={20} aria-hidden="true" /></span>
            <div>
              <b>{file.name}</b>
              <small>
                {busy && mode === "attach" ? <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><CapsuleSpinner size={14} />Uploading prescription…</span> : uploaded ? <span style={{ color: "var(--ph-ok)", display: "inline-flex", alignItems: "center", gap: 4 }}><Check size={13} weight="bold" aria-hidden="true" />Uploaded · {size(file.size)}</span> : size(file.size)}
              </small>
            </div>
            <button type="button" className="dz-x" aria-label="Remove prescription" onClick={clear}><X size={16} aria-hidden="true" /></button>
          </div>
          {mode === "send" && (
            <div className="dz-actions">
              <button type="button" className="dz-btn dz-btn-primary" onClick={() => void send()} disabled={busy} aria-busy={busy}>
                {busy ? <><CapsuleSpinner size={18} tone="onBrand" />Uploading prescription…</> : "Send to pharmacist"}
              </button>
            </div>
          )}
        </div>
      )}
      {error && <p className="dz-err" role="alert">{error}</p>}
    </div>
  );
}
