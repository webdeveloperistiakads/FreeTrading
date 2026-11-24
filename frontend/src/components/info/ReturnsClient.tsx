"use client";

import { FileDrop, Radio, TextInput } from "@/components/forms";
import { useState } from "react";
import { Check, Hash, MapPin, WarningCircle, X, XCircle } from "@phosphor-icons/react";
import { Modal, useToast } from "@/components/ui/overlays";
import { DropdownSelect } from "@/components/ui/dropdown";
import { PageLoaderInline } from "@/components/loading/PageLoader";
import { checkEligibility, ORDER_ID_RE, type Eligibility } from "@/lib/mock/tracking";
import { returnReasons } from "@/lib/content/pages";

/** The eligibility checker card in the Returns hero. Try FT-24A7K9 (eligible), FT-OLD111 (expired), FT-GROC22 (not returnable). */
export function EligibilityChecker({ onStart }: { onStart: () => void }) {
  const [id, setId] = useState("");
  const [bad, setBad] = useState(false);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<Eligibility | null>(null);
  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    const ok = ORDER_ID_RE.test(id.trim());
    setBad(!ok);
    if (!ok) return;
    setBusy(true);
    setRes(await checkEligibility(id));
    setBusy(false);
  };
  const tone = res?.state === "yes" ? "ok" : res?.state === "expired" ? "warn" : "bad";
  return (
    <form onSubmit={run} noValidate className="i-card grid gap-4 !p-6">
      <div>
        <b className="text-[1rem]">Can I return it?</b>
        <p className="text-[0.8438rem] text-muted">Enter your order ID to check your return window.</p>
      </div>
      <TextInput label="Order ID" required icon={Hash} value={id} onChange={(e) => setId(e.target.value.toUpperCase())} placeholder="FT-24A7K9" error={bad ? "Order IDs look like FT-24A7K9" : undefined} />
      <button type="submit" disabled={busy} className="inline-flex h-12 items-center justify-center gap-2.5 rounded-control bg-brand text-[0.9375rem] font-bold text-white hover:bg-brand-hover">
        {busy ? <><PageLoaderInline variant="returns" />Checking…</> : "Check my eligibility"}
      </button>
      <div aria-live="polite">
        {res && (
          <div className="flex gap-3 rounded-xl p-3.5 text-[0.875rem]" style={{ background: tone === "ok" ? "var(--ok-soft)" : tone === "warn" ? "rgba(245,165,36,.14)" : "rgba(240,68,56,.1)" }}>
            {tone === "ok" ? <Check size="1.25rem" weight="bold" className="mt-0.5 shrink-0 text-[var(--ok)]" aria-hidden="true" /> : <WarningCircle size="1.25rem" className="mt-0.5 shrink-0" style={{ color: tone === "warn" ? "var(--warn)" : "var(--danger-c)" }} aria-hidden="true" />}
            <div>
              {res.item && <b className="block">{res.item}</b>}
              <span>{res.message}</span>
              {res.state === "yes" && <button type="button" onClick={onStart} className="mt-2 block font-bold text-brand hover:underline">Start a return</button>}
            </div>
          </div>
        )}
      </div>
    </form>
  );
}

const steps = ["Item", "Reason", "Pickup"];

/** Three-step return request (mock). */
export function ReturnFlow({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const push = useToast((s) => s.push);
  const [step, setStep] = useState(0);
  const [item, setItem] = useState("earbuds");
  const [reason, setReason] = useState("Damaged or defective");
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [addr, setAddr] = useState("House 12, Road 7, Sector 4, Uttara, Dhaka");
  const [slot, setSlot] = useState("tomorrow-am");

  const finish = () => {
    onOpenChange(false);
    setStep(0);
    push("Return requested. A rider will collect it at your chosen time.");
  };
  return (
    <Modal open={open} onOpenChange={onOpenChange} title="Start a return">
      <ol className="mb-5 flex items-center gap-2" aria-label="Progress">
        {steps.map((s, i) => (
          <li key={s} className="flex flex-1 items-center gap-2 text-[0.7812rem] font-bold" style={{ color: i <= step ? "var(--brand)" : "var(--muted)" }} aria-current={i === step ? "step" : undefined}>
            <span className="grid size-6 place-items-center rounded-full text-[0.6875rem]" style={{ background: i <= step ? "var(--brand)" : "var(--faint)", color: i <= step ? "#fff" : "var(--muted)" }}>{i + 1}</span>{s}
          </li>
        ))}
      </ol>
      {step === 0 && (
        <div className="grid gap-2.5" role="radiogroup" aria-label="Select the item">
          {[["earbuds", "Wireless earbuds · ৳1,290"], ["case", "Silicone case · ৳250"]].map(([v, l]) => (
            <Radio key={v} card name="item" checked={item === v} onChange={() => setItem(v as string)} label={l} />
          ))}
        </div>
      )}
      {step === 1 && (
        <div className="grid gap-4">
          <div className="i-field">Reason
            <DropdownSelect variant="field" value={reason} onValueChange={setReason} options={returnReasons.map((r) => ({ value: r, label: r }))} width="trigger" aria-label="Reason" />
          </div>
          <FileDrop label="Photos" optional file={photoFile} onChange={setPhotoFile} />
        </div>
      )}
      {step === 2 && (
        <div className="grid gap-4">
          <TextInput label="Pickup address" required icon={MapPin} value={addr} onChange={(e) => setAddr(e.target.value)} />
          <div className="i-field">Pickup time
            <DropdownSelect variant="field" value={slot} onValueChange={setSlot} width="trigger" aria-label="Pickup time" options={[{ value: "tomorrow-am", label: "Tomorrow, 10 AM – 1 PM" }, { value: "tomorrow-pm", label: "Tomorrow, 2 – 6 PM" }, { value: "day-after", label: "Day after, 10 AM – 6 PM" }]} />
          </div>
        </div>
      )}
      <div className="mt-6 flex justify-between gap-3">
        <button type="button" onClick={() => (step === 0 ? onOpenChange(false) : setStep(step - 1))} className="h-11 rounded-control border border-line px-5 text-[0.875rem] font-bold hover:border-brand">{step === 0 ? "Cancel" : "Back"}</button>
        <button type="button" onClick={() => (step === 2 ? finish() : setStep(step + 1))} className="h-11 rounded-control bg-brand px-6 text-[0.875rem] font-bold text-white hover:bg-brand-hover">{step === 2 ? "Request pickup" : "Continue"}</button>
      </div>
    </Modal>
  );
}

export function ReturnsHeroActions({ children }: { children?: React.ReactNode }) {
  return <>{children}</>;
}

export const Tick = ({ ok }: { ok: boolean }) => (ok ? <Check size="1rem" weight="bold" className="mt-1 shrink-0 text-[var(--ok)]" aria-hidden="true" /> : <X size="1rem" weight="bold" className="mt-1 shrink-0 text-[var(--danger-c)]" aria-hidden="true" />);
export { XCircle };
