import { photos } from "./photos";
import type { Product } from "@/types";

export type MedicineCategory = "rx" | "pain" | "vitamins" | "syrups" | "diabetes" | "devices" | "baby" | "herbal";
export type Condition = "fever" | "cold" | "gastric" | "diabetes" | "heart" | "skin" | "mother-baby" | "cold-chain";
export type Stock = "in" | "low";

export interface Medicine {
  id: string;
  slug: string;
  brand: string;
  generic: string;
  strength: string;
  form: string;
  /** "10 tablets / strip" */
  packLabel: string;
  /** What the price is for: strip, box, bottle, sachet, vial, piece, tube */
  unit: string;
  /** > 1: also sold as a box of this many strips (price = strip price x this) */
  stripsPerBox: number;
  price: number;
  mrp?: number;
  rx: boolean;
  stock: Stock;
  manufacturer: string;
  category: MedicineCategory;
  conditions: Condition[];
  image: string;
  /** The photo if the file exists, otherwise undefined (the UI then shows its soft fallback). */
  imageSrc?: string;
}

type Row = [string, string, string, string, string, string, number, number, number | undefined, boolean, Stock, string, MedicineCategory, Condition[]];
// brand, generic, strength, form, packLabel, unit, stripsPerBox, price, mrp, rx, stock, manufacturer, category, conditions
const rows: Row[] = [
  ["Feverin", "Paracetamol", "500 mg", "Tablet", "10 tablets / strip", "strip", 10, 12, 14, false, "in", "Medisun Pharma", "pain", ["fever"]],
  ["Gastrocap", "Omeprazole", "20 mg", "Capsule", "10 capsules / strip", "strip", 10, 50, 60, true, "in", "Novacare Labs", "rx", ["gastric"]],
  ["Allerfree", "Cetirizine", "10 mg", "Tablet", "10 tablets / strip", "strip", 10, 30, 35, false, "in", "Ralston Healthcare", "pain", ["cold", "skin"]],
  ["Glucomet", "Metformin", "500 mg", "Tablet", "10 tablets / strip", "strip", 10, 40, undefined, true, "low", "Medisun Pharma", "diabetes", ["diabetes"]],
  ["Sunvita D3", "Cholecalciferol", "2000 IU", "Capsule", "30 capsules / box", "box", 1, 360, 420, false, "in", "Orbis Nutrition", "vitamins", []],
  ["Amlopress", "Amlodipine", "5 mg", "Tablet", "10 tablets / strip", "strip", 10, 45, undefined, true, "in", "Novacare Labs", "rx", ["heart"]],
  ["Rehydra", "Oral rehydration salts", "20.5 g", "Sachet", "1 sachet", "sachet", 1, 6, undefined, false, "in", "Ralston Healthcare", "pain", ["gastric"]],
  ["Coflex", "Dextromethorphan", "10 mg / 5 ml", "Syrup", "100 ml bottle", "bottle", 1, 95, 110, false, "in", "Medisun Pharma", "syrups", ["cold"]],
  ["Painease", "Paracetamol", "650 mg", "Tablet", "10 tablets / strip", "strip", 10, 18, 20, false, "in", "Ralston Healthcare", "pain", ["fever"]],
  ["Ibufen", "Ibuprofen", "400 mg", "Tablet", "10 tablets / strip", "strip", 10, 25, 30, false, "in", "Novacare Labs", "pain", ["fever"]],
  ["Acidfix", "Antacid (Al + Mg hydroxide)", "200 ml", "Suspension", "200 ml bottle", "bottle", 1, 120, 135, false, "in", "Medisun Pharma", "syrups", ["gastric"]],
  ["Pantoloc", "Pantoprazole", "40 mg", "Tablet", "14 tablets / strip", "strip", 5, 98, 110, true, "in", "Novacare Labs", "rx", ["gastric"]],
  ["Montelair", "Montelukast", "10 mg", "Tablet", "10 tablets / strip", "strip", 3, 140, 160, true, "in", "Ralston Healthcare", "rx", ["cold"]],
  ["Azithro", "Azithromycin", "500 mg", "Tablet", "6 tablets / strip", "strip", 1, 180, 200, true, "in", "Medisun Pharma", "rx", ["cold"]],
  ["Cefix", "Cefixime", "200 mg", "Capsule", "10 capsules / strip", "strip", 2, 220, 250, true, "low", "Novacare Labs", "rx", []],
  ["Losarton", "Losartan", "50 mg", "Tablet", "10 tablets / strip", "strip", 3, 65, 75, true, "in", "Ralston Healthcare", "rx", ["heart"]],
  ["Atorva", "Atorvastatin", "10 mg", "Tablet", "10 tablets / strip", "strip", 3, 85, undefined, true, "in", "Medisun Pharma", "rx", ["heart"]],
  ["Glimepro", "Glimepiride", "2 mg", "Tablet", "10 tablets / strip", "strip", 3, 55, 65, true, "in", "Novacare Labs", "diabetes", ["diabetes"]],
  ["Insulex 30/70", "Human insulin (30/70)", "100 IU / ml", "Injection", "10 ml vial", "vial", 1, 620, 680, true, "in", "Orbis Nutrition", "diabetes", ["diabetes", "cold-chain"]],
  ["Vitaplex C", "Vitamin C", "500 mg", "Effervescent tablet", "10 tablets / tube", "tube", 1, 140, 160, false, "in", "Orbis Nutrition", "vitamins", ["cold"]],
  ["Zincora", "Zinc sulphate", "20 mg", "Tablet", "10 tablets / strip", "strip", 5, 35, 40, false, "in", "Ralston Healthcare", "vitamins", ["gastric", "mother-baby"]],
  ["Calcimax", "Calcium + Vitamin D3", "500 mg / 200 IU", "Tablet", "30 tablets / box", "box", 1, 280, 320, false, "in", "Orbis Nutrition", "vitamins", []],
  ["Omegaplus", "Omega-3 fish oil", "1000 mg", "Capsule", "30 capsules / box", "box", 1, 650, 720, false, "in", "Orbis Nutrition", "vitamins", ["heart"]],
  ["Dermacalm", "Hydrocortisone cream", "1%, 15 g", "Cream", "15 g tube", "tube", 1, 85, 95, true, "in", "Ralston Healthcare", "rx", ["skin"]],
  ["Clearskin", "Clotrimazole cream", "1%, 15 g", "Cream", "15 g tube", "tube", 1, 70, 80, false, "in", "Medisun Pharma", "pain", ["skin"]],
  ["Accuread Glucometer", "Blood glucose meter", "with 10 strips", "Device", "1 meter + strips", "box", 1, 1450, 1650, false, "in", "Accuread Health", "devices", ["diabetes"]],
  ["Cardiosense BP Monitor", "Digital blood pressure monitor", "upper arm", "Device", "1 monitor", "piece", 1, 2450, 2800, false, "in", "Accuread Health", "devices", ["heart"]],
  ["Thermoquick", "Digital thermometer", "10 second", "Device", "1 thermometer", "piece", 1, 220, 260, false, "in", "Accuread Health", "devices", ["fever"]],
  ["Tummy Calm", "Gripe water (dill + ginger)", "100 ml", "Liquid", "100 ml bottle", "bottle", 1, 130, 150, false, "in", "Babycare Naturals", "baby", ["mother-baby", "gastric"]],
  ["Tulsi Drops", "Holy basil extract", "30 ml", "Drops", "30 ml bottle", "bottle", 1, 160, 180, false, "in", "Shifa Unani", "herbal", ["cold"]],
  ["Sharbat Sehat", "Unani digestive tonic", "200 ml", "Syrup", "200 ml bottle", "bottle", 1, 180, 200, false, "in", "Shifa Unani", "herbal", ["gastric"]],
];

const slugify = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");

export const medicines: Medicine[] = rows.map(([brand, generic, strength, form, packLabel, unit, stripsPerBox, price, mrp, rx, stock, manufacturer, category, conditions], i) => {
  const slug = slugify(`${brand} ${strength}`);
  return { id: `m${i + 1}`, slug, brand, generic, strength, form, packLabel, unit, stripsPerBox, price, mrp, rx, stock, manufacturer, category, conditions, image: `/images/medicine/${slug}.webp`, imageSrc: photos([`/images/medicine/${slug}.webp`])[0] };
});

export const medicineBySlug = (slug: string) => medicines.find((m) => m.slug === slug);

/* ------------------------------------------------------------------ medicines as shop products (so cart, checkout and invoices just work) */

const SELLERS = ["green-cross-pharmacy", "lifeline-pharmacy"] as const;

/** The product id a medicine (or its box) is sold under. */
export const medicineProductId = (m: Medicine, box = false) => `med-${m.id}${box ? "-box" : ""}`;

function toProduct(m: Medicine, i: number, box: boolean): Product {
  const n = box ? m.stripsPerBox : 1;
  const price = m.price * n;
  const mrp = m.mrp ? m.mrp * n : undefined;
  const img = photos([m.image]);
  return {
    id: medicineProductId(m, box),
    slug: box ? `${m.slug}-box` : m.slug,
    title: `${m.brand} ${m.strength}${box ? `, box of ${m.stripsPerBox} ${m.unit}s` : ""} (${m.generic})`,
    categorySlug: "medicine",
    subcategory: m.form,
    sellerSlug: SELLERS[i % 2] as string,
    price,
    oldPrice: mrp && mrp > price ? mrp : undefined,
    rating: 4.5 + ((i * 3) % 5) / 10,
    reviewCount: 40 + ((i * 37) % 300),
    questionCount: 0,
    returnDays: 3,
    cod: true,
    tint: "mint",
    images: img,
    rx: m.rx,
    createdAt: new Date(Date.UTC(2026, 9, 1) - i * 86400000).toISOString(),
    about: [`${m.generic} ${m.strength}, ${m.form.toLowerCase()}`, m.packLabel, `Made by ${m.manufacturer}`, ...(m.rx ? ["Needs a valid prescription. A pharmacist verifies it before your order ships."] : [])],
  };
}

export const medicineProducts: Product[] = medicines.flatMap((m, i) => [toProduct(m, i, false), ...(m.stripsPerBox > 1 ? [toProduct(m, i, true)] : [])]);
