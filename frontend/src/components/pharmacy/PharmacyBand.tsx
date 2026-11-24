import Image from "next/image";
import { Link } from "@/lib/view-transitions";
import { Check, Pill, ShieldCheck, Truck, UploadSimple } from "@/components/ui/icons";
import { photo } from "@/mock/photos";
import { medicines } from "@/mock/medicines";
import { MedicineRender } from "@/components/pharmacy/MedicinePack";
import "./pharmacy.css";

const SHOTS = [
  { src: "/images/medicine/band-1.webp", cls: "", style: { left: "18%", top: "16%", width: "46%", aspectRatio: "1" } },
  { src: "/images/medicine/band-2.webp", cls: "", style: { right: "6%", top: "30%", width: "38%", aspectRatio: "1" } },
  { src: "/images/medicine/band-3.webp", cls: "pb-photo-3", style: { left: "34%", bottom: "6%", width: "30%", aspectRatio: "1" } },
];

/** The "Freya Pharmacy" band on the home page. */
export function PharmacyBand() {
  const shots = SHOTS.map((s) => ({ ...s, ok: photo(s.src) }));
  const anyPhoto = shots.some((s) => s.ok);
  return (
    <section className="pb" aria-labelledby="pharmacy-band">
      <div className="pb-left">
        <span className="pb-eyebrow"><Pill size="0.9375rem" weight="fill" aria-hidden="true" />FREYA PHARMACY</span>
        <h2 id="pharmacy-band">Genuine medicine,<em>delivered to your door.</em></h2>
        <p className="pb-lead">Order everyday medicine, vitamins and health devices from licensed pharmacies. Upload a prescription and a pharmacist checks every order before it ships.</p>
        <div className="pb-actions">
          <Link href="/medicine" className="pb-btn pb-btn-primary"><Pill size="1.125rem" aria-hidden="true" />Shop medicine</Link>
          <Link href="/medicine#prescription" className="pb-btn pb-btn-ghost"><UploadSimple size="1.125rem" aria-hidden="true" />Upload prescription</Link>
        </div>
        <div className="pb-ticks">
          {["Licensed pharmacies only", "Pharmacist-checked", "Cash on delivery"].map((t) => (
            <span key={t}><Check size="0.9375rem" weight="bold" aria-hidden="true" />{t}</span>
          ))}
        </div>
      </div>
      <div className="pb-right" aria-hidden="true">
        {anyPhoto ? (
          shots.map((s, i) => s.ok && (
            <div key={s.src} className={`pb-photo ${s.cls}`} style={s.style}>
              <Image src={s.src} alt="" fill sizes="240px" className="object-contain" priority={i === 0} />
            </div>
          ))
        ) : (
          <>
            <div className="pb-r pb-r1"><MedicineRender medicine={medicines[0]!} /></div>
            <div className="pb-r pb-r2"><MedicineRender medicine={medicines[2]!} /></div>
            <div className="pb-r pb-r3 pb-photo-3"><MedicineRender medicine={medicines[7]!} /></div>
          </>
        )}
        <div className="pb-glass pb-glass-fast" style={{ left: "4%", top: "9%" }}>
          <span className="t" style={{ background: "rgb(248 107 27 / 0.13)", color: "#f86b1b" }}><Truck size="1.125rem" /></span>
          <div><b>Same-day in Dhaka</b><small>Order before 4 PM</small></div>
        </div>
        <div className="pb-glass" style={{ left: "4%", bottom: "9%" }}>
          <span className="t" style={{ background: "var(--ph-ok-soft)", color: "var(--ph-ok)" }}><ShieldCheck size="1.125rem" /></span>
          <div><b>Prescription verified</b><small>Checked by pharmacist · 2 min ago</small></div>
        </div>
      </div>
    </section>
  );
}
