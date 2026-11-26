"use client";

import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Check, Hash, MapPinLine, Package, WarningCircle } from "@phosphor-icons/react";
import { PageLoaderInline } from "@/components/loading/PageLoader";
import { PhoneInput, SubmitButton, TextInput } from "@/components/forms";
import { trackOrder as c } from "@/lib/content/footer-pages";
import { BD_PHONE_RE, type TrackResult } from "@/lib/mock/tracking";
import { lookupTracking, ORDER_ID_RE } from "@/lib/track";

const PATH = "M16 130 C60 130 70 50 130 70 S210 130 260 60 S330 30 344 30";

function Route({ progress, from, to }: { progress: number; from: string; to: string }) {
  const path = useRef<SVGPathElement>(null);
  const [pt, setPt] = useState({ x: 16, y: 130, len: 1 });
  useEffect(() => {
    const p = path.current;
    if (!p) return;
    const len = p.getTotalLength();
    const at = p.getPointAtLength(len * progress);
    setPt({ x: at.x, y: at.y, len });
  }, [progress]);
  return (
    <div className="relative h-[10.625rem] overflow-hidden rounded-2xl border border-line" style={{ backgroundColor: "var(--bg)", backgroundImage: "radial-gradient(var(--border) 1px, transparent 1px)", backgroundSize: "16px 16px" }}>
      <svg viewBox="0 0 360 170" className="size-full" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
        <path ref={path} d={PATH} fill="none" stroke="var(--border)" strokeWidth="3" strokeDasharray="2 7" strokeLinecap="round" />
        <path d={PATH} fill="none" stroke="var(--brand)" strokeWidth="3.4" strokeLinecap="round" strokeDasharray={`${pt.len * progress} ${pt.len}`} />
        <circle cx="16" cy="130" r="5" fill="var(--brand)" />
        <circle cx="344" cy="30" r="5" fill="none" stroke="var(--ink)" strokeWidth="2" />
        <g transform={`translate(${pt.x} ${pt.y})`}>
          <circle r="10" fill="var(--brand)" opacity="0.3" style={{ transformOrigin: "center", transformBox: "fill-box", animation: "i-halo 1.8s ease-out infinite" }} />
          <circle r="6.5" fill="var(--brand)" stroke="var(--surface)" strokeWidth="2.5" />
        </g>
      </svg>
      <span className="absolute bottom-2 left-3 text-[0.7188rem] font-bold text-muted">{from}</span>
      <span className="absolute right-3 top-2 text-[0.7188rem] font-bold text-muted">{to}</span>
    </div>
  );
}

export function TrackOrderView() {
  const sp = useSearchParams();
  const [phone, setPhone] = useState(sp.get("phone") ?? "");
  const [id, setId] = useState(sp.get("id") ?? "");
  const [errs, setErrs] = useState<{ phone?: string; id?: string }>({});
  const [state, setState] = useState<"empty" | "loading" | "found" | "missing">("empty");
  const [parcels, setParcels] = useState<TrackResult[]>([]);
  const [shown, setShown] = useState(0);
  const [problem, setProblem] = useState<string | null>(null);
  const res = parcels[shown] ?? null;

  const run = async (p: string, i: string) => {
    const e: typeof errs = {};
    if (!BD_PHONE_RE.test(p.trim())) e.phone = "Enter an 11 digit number starting with 01";
    if (!ORDER_ID_RE.test(i.trim())) e.id = "Order IDs look like FT-261109-0042";
    setErrs(e);
    if (e.phone || e.id) return;
    setState("loading");
    setProblem(null);
    setShown(0);
    try {
      const r = await lookupTracking(p, i);
      setParcels(r ?? []);
      setState(r ? "found" : "missing");
    } catch (error) {
      setProblem((error as Error).message);
      setState("missing");
    }
  };

  useEffect(() => {
    const p = sp.get("phone"), i = sp.get("id");
    if (p && i) void run(p, i);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[26.25rem_1fr]">
      <form noValidate className="i-card grid gap-4" onSubmit={(e) => { e.preventDefault(); void run(phone, id); }}>
        <PhoneInput label={c.form.phoneLabel} required value={phone} onChange={setPhone} error={errs.phone} valid={!errs.phone && phone.length === 11} />
        <TextInput label={c.form.idLabel} required icon={Hash} value={id} onChange={(e) => setId(e.target.value.toUpperCase())} placeholder="FT-261109-0042" error={errs.id} valid={!errs.id && ORDER_ID_RE.test(id.trim())} />
        <SubmitButton status={state === "loading" ? "loading" : "idle"} labels={{ idle: c.form.button, loading: "Tracking…" }} />
        <p className="text-[0.7812rem] text-muted">{c.form.helper}</p>
      </form>

      <div className="i-card min-h-[20rem]" aria-live="polite">
        {state === "empty" && (
          <div className="grid h-full min-h-[17.5rem] place-items-center text-center">
            <div>
              <span className="i-ico mx-auto !size-14"><Package size="1.75rem" aria-hidden="true" /></span>
            </div>
          </div>
        )}
        {state === "loading" && (
          <div className="grid min-h-[17.5rem] place-items-center"><span className="inline-flex items-center gap-3 font-semibold text-muted"><PageLoaderInline variant="track" size="2.125rem" />Finding your parcel…</span></div>
        )}
        {state === "missing" && (
          <div role="alert" className="grid min-h-[17.5rem] place-items-center text-center">
            <div>
              <span className="i-ico red mx-auto !size-14"><WarningCircle size="1.75rem" aria-hidden="true" /></span>
              <p className="mt-4 max-w-[26rem] text-[0.9375rem] font-semibold">{problem ?? c.form.notFound}</p>
            </div>
          </div>
        )}
        {state === "found" && res && (
          <div>
            {parcels.length > 1 && (
              <div role="group" aria-label="Parcel" className="mb-4 flex flex-wrap gap-2">
                {parcels.map((_, i) => (
                  <button key={i} type="button" aria-pressed={i === shown} onClick={() => setShown(i)} className={`rounded-full border px-3 py-1.5 text-sm font-semibold ${i === shown ? "border-brand bg-brand-soft text-brand" : "border-line"}`}>Parcel {i + 1}</button>
                ))}
              </div>
            )}
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="text-[0.7188rem] font-bold uppercase tracking-wider text-muted">Order {res.id} · {res.items} item{res.items > 1 ? "s" : ""}</div>
                <h2 className="mt-1 text-[1.375rem] font-extrabold">{res.headline}</h2>
                <p className="mt-0.5 flex items-center gap-1.5 text-[0.875rem] text-muted"><MapPinLine size="1rem" aria-hidden="true" />{res.eta}</p>
              </div>
              <span className="i-chip brand">{res.chip}</span>
            </div>
            <div className="mt-5"><Route progress={res.progress} from={res.from} to={res.to} /></div>
            <ol className="mt-6 grid">
              {res.steps.map((s, i) => (
                <li key={s.key} className="relative flex gap-4 pb-6 last:pb-0">
                  {i < res.steps.length - 1 && <span aria-hidden="true" className="absolute left-[0.8125rem] top-7 h-[calc(100%-1.75rem)] w-0.5" style={{ background: s.state === "done" ? "var(--brand)" : "var(--border)" }} />}
                  <span className="relative z-10 grid size-7 shrink-0 place-items-center rounded-full border-2" style={s.state === "todo" ? { borderColor: "var(--border)", background: "var(--surface)" } : { borderColor: "var(--brand)", background: s.state === "done" ? "var(--brand)" : "var(--surface)", animation: s.state === "current" ? "i-pulse 1.8s ease-out infinite" : undefined }}>
                    {s.state === "done" && <Check size="0.875rem" weight="bold" color="#fff" aria-hidden="true" />}
                    {s.state === "current" && <span className="size-2.5 rounded-full bg-brand" />}
                  </span>
                  <div className="flex flex-1 flex-wrap justify-between gap-x-4">
                    <div>
                      <b className={`text-[0.9062rem] ${s.state === "todo" ? "text-muted" : ""}`}>{s.title}</b>
                      {s.detail && <p className="text-[0.8125rem] text-muted">{s.detail}</p>}
                    </div>
                    {s.time && <span className="text-[0.7812rem] text-muted">{s.time}</span>}
                  </div>
                </li>
              ))}
            </ol>
          </div>
        )}
      </div>
    </div>
  );
}
