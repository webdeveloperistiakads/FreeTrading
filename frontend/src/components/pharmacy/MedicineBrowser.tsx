"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { Baby, CloudRain, Fire, FileText, Heartbeat, Info, Pill, ShieldCheck, Smiley, Thermometer, Drop, Truck, SquaresFour, Phone as PhoneIcon } from "@/components/ui/icons";
import { Button } from "@/components/ui/button";
import { DropdownSelect } from "@/components/ui/dropdown";
import { SegmentedControl } from "@/components/ui/primitives";
import { Photo } from "@/components/ui/photo";
import { MedicineCard } from "@/components/pharmacy/MedicineCard";
import { MedicineRender } from "@/components/pharmacy/MedicinePack";
import { MedicineCardSkeleton } from "@/components/pharmacy/MedicineCardSkeleton";
import { MedicineSearch } from "@/components/pharmacy/MedicineSearch";
import { PrescriptionUpload } from "@/components/pharmacy/PrescriptionUpload";
import { medicineProductId, medicineProducts, medicines, type Condition, type MedicineCategory } from "@/mock/medicines";
import "./pharmacy.css";

const sales = new Map(medicineProducts.map((p) => [p.id, p.reviewCount]));
const PAGE = 12;

export const conditions: { id: Condition | "all"; label: string; icon: React.ReactNode }[] = [
  { id: "all", label: "All", icon: <SquaresFour size={15} /> },
  { id: "fever", label: "Fever & pain", icon: <Thermometer size={15} /> },
  { id: "cold", label: "Cold & flu", icon: <CloudRain size={15} /> },
  { id: "gastric", label: "Gastric & acidity", icon: <Fire size={15} /> },
  { id: "diabetes", label: "Diabetes care", icon: <Drop size={15} /> },
  { id: "heart", label: "Heart & BP", icon: <Heartbeat size={15} /> },
  { id: "skin", label: "Skin care", icon: <Smiley size={15} /> },
  { id: "mother-baby", label: "Mother & baby", icon: <Baby size={15} /> },
  { id: "cold-chain", label: "Cold-chain", icon: <Truck size={15} /> },
];

const categories: { id: MedicineCategory; label: string; count: number }[] = [
  { id: "rx", label: "Prescription medicine", count: 1240 },
  { id: "pain", label: "Pain & fever (OTC)", count: 186 },
  { id: "vitamins", label: "Vitamins & supplements", count: 312 },
  { id: "syrups", label: "Syrups & liquids", count: 204 },
  { id: "diabetes", label: "Diabetes care", count: 71 },
  { id: "devices", label: "Medical devices", count: 96 },
  { id: "baby", label: "Baby care", count: 148 },
  { id: "herbal", label: "Herbal & Unani", count: 122 },
];

type Sort = "best" | "price-asc" | "price-desc" | "name";
const sorts = [
  { value: "best", label: "Best selling" },
  { value: "price-asc", label: "Price low to high" },
  { value: "price-desc", label: "Price high to low" },
  { value: "name", label: "Name A–Z" },
];
const types = ["All", "OTC", "Prescription (Rx)"] as const;

export function MedicinePage() {
  const params = useSearchParams();
  const [q, setQ] = useState("");
  const [cond, setCond] = useState<Condition | "all">("all");
  const [cat, setCat] = useState<MedicineCategory | null>(null);
  const [type, setType] = useState<(typeof types)[number]>("All");
  const [sort, setSort] = useState<Sort>("best");
  const [shown, setShown] = useState(PAGE);
  const [loading, setLoading] = useState(true);
  const first = useRef(true);

  useEffect(() => {
    const c = params.get("condition");
    if (c && conditions.some((x) => x.id === c)) setCond(c as Condition);
    const query = params.get("q");
    if (query) setQ(query);
  }, [params]);

  // A short skeleton whenever the list changes, like the real service will have
  useEffect(() => {
    setLoading(true);
    const id = setTimeout(() => setLoading(false), first.current ? 600 : 350);
    first.current = false;
    return () => clearTimeout(id);
  }, [q, cond, cat, type, sort]);
  useEffect(() => setShown(PAGE), [q, cond, cat, type, sort]);

  const list = useMemo(() => {
    const s = q.trim().toLowerCase();
    const out = medicines.filter(
      (m) =>
        (cond === "all" || m.conditions.includes(cond)) &&
        (!cat || m.category === cat) &&
        (type === "All" || (type === "OTC" ? !m.rx : m.rx)) &&
        (!s || [m.brand, m.generic, m.manufacturer].some((x) => x.toLowerCase().includes(s))),
    );
    const by: Record<Sort, (a: (typeof out)[number], b: (typeof out)[number]) => number> = {
      best: (a, b) => (sales.get(medicineProductId(b)) ?? 0) - (sales.get(medicineProductId(a)) ?? 0),
      "price-asc": (a, b) => a.price - b.price,
      "price-desc": (a, b) => b.price - a.price,
      name: (a, b) => a.brand.localeCompare(b.brand),
    };
    return [...out].sort(by[sort]);
  }, [q, cond, cat, type, sort]);

  return (
    <div className="space-y-10">
      <section className="mp-hero" aria-label="Search and prescription">
        <div className="mp-card glow">
          <div className="mp-eyebrow"><ShieldCheck size={16} weight="fill" aria-hidden="true" />Licensed pharmacy partners</div>
          <h1 className="mp-title">Freya <em>Pharmacy</em></h1>
          <p className="mp-sub">3,400+ genuine medicines. Search by brand or generic name.</p>
          <MedicineSearch query={q} onQuery={setQ} />
          <div className="mp-chips">
            <span>Popular:</span>
            {["Paracetamol", "Omeprazole", "Vitamin D3", "ORS", "Insulin"].map((c) => (
              <button key={c} type="button" className="mp-chip" onClick={() => setQ(c === "Vitamin D3" ? "cholecalciferol" : c === "ORS" ? "rehydration" : c)}>{c}</button>
            ))}
          </div>
        </div>
        <div className="mp-card rxbox" id="prescription">
          <h3><span className="t"><FileText size={20} aria-hidden="true" /></span>Have a prescription?</h3>
          <p>Upload it and our pharmacist builds your cart. We call you to confirm before anything ships.</p>
          <PrescriptionUpload mode="send" />
          <div className="rx-steps">
            <span><i>1</i>Upload</span><span aria-hidden="true">·</span><span><i>2</i>Pharmacist calls</span><span aria-hidden="true">·</span><span><i>3</i>Delivered</span>
          </div>
        </div>
      </section>

      <section aria-labelledby="browse" className="space-y-4">
        <h2 id="browse" className="text-[26px]">Browse categories</h2>
        <div className="mp-cats">
          {categories.map((c) => {
            const rep = medicines.find((m) => m.category === c.id);
            return (
              <button key={c.id} type="button" className="mp-cat" aria-pressed={cat === c.id} onClick={() => setCat(cat === c.id ? null : c.id)}>
                <span className="im">{rep?.imageSrc ? <Photo src={rep.imageSrc} alt="" fit="contain" fallbackFor="medicine" sizes="120px" className="size-full" /> : rep ? <span className="im-render"><MedicineRender medicine={rep} /></span> : null}</span>
                <b>{c.label}</b>
                <small>{c.count.toLocaleString("en-US")}</small>
              </button>
            );
          })}
        </div>
      </section>

      <section aria-label="Medicines" className="space-y-4">
        <div>
          <h2 className="mb-3 text-[22px]">Shop by condition</h2>
          <div className="mp-conds" role="group" aria-label="Condition">
            {conditions.map((c) => (
              <button key={c.id} type="button" className="mp-chip" aria-pressed={cond === c.id} onClick={() => setCond(c.id)}>{c.icon}{c.label}</button>
            ))}
          </div>
        </div>
        <div className="mp-bar">
          <SegmentedControl label="Medicine type" options={[...types]} value={type} onChange={setType} />
          <div className="flex items-center gap-3">
            <span className="mp-count" aria-live="polite">{loading ? "Loading…" : `${list.length} medicine${list.length === 1 ? "" : "s"}`}</span>
            <DropdownSelect aria-label="Sort by" prefix="Sort:" variant="pill" align="end" label="Sort by" value={sort} onValueChange={(v) => setSort(v as Sort)} options={sorts} />
          </div>
        </div>

        {loading ? (
          <div className="mc-grid">{Array.from({ length: 8 }, (_, i) => <MedicineCardSkeleton key={i} />)}</div>
        ) : list.length === 0 ? (
          <p className="rounded-card border border-line bg-surface p-8 text-center text-muted">No medicine matches these filters. <button type="button" className="font-semibold text-brand underline" onClick={() => { setQ(""); setCond("all"); setCat(null); setType("All"); }}>Clear filters</button></p>
        ) : (
          <div className="mc-grid">{list.slice(0, shown).map((m) => <MedicineCard key={m.id} medicine={m} />)}</div>
        )}
        {!loading && shown < list.length && (
          <div className="flex justify-center"><Button variant="outline" size="lg" onClick={() => setShown((n) => n + PAGE)}>Load more</Button></div>
        )}
      </section>

      <div className="mp-info" role="note">
        <Info size={22} aria-hidden="true" />
        <div>
          <b>Items marked Rx need a valid prescription</b>
          <p>Add them to your cart as usual. At checkout you upload the prescription, and a pharmacist verifies it before your order ships.</p>
        </div>
      </div>

      <div className="mp-trust">
        {[
          [ShieldCheck, "Licensed pharmacies", "Only DGDA-licensed partners sell medicine here."],
          [Pill, "100% genuine", "Sourced from the manufacturer or authorised distributor."],
          [PhoneIcon, "Pharmacist support", "Questions about a medicine? Call 09612-345678."],
          [Truck, "Cold-chain delivery", "Insulin and vaccines ship in insulated boxes."],
        ].map(([I, t, d]) => {
          const Icon = I as typeof Pill;
          return (
            <div key={t as string}>
              <span className="t"><Icon size={20} aria-hidden="true" /></span>
              <div><b>{t as string}</b><p>{d as string}</p></div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
