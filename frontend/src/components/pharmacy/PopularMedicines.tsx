import { Link } from "@/lib/view-transitions";
import { MedicineCard } from "@/components/pharmacy/MedicineCard";
import { medicineProductId, medicineProducts, medicines } from "@/mock/medicines";
import "./pharmacy.css";

const sales = new Map(medicineProducts.map((p) => [p.id, p.reviewCount]));

/** "Popular in Medicine": the five best-selling medicines and a link to the whole shelf. */
export function PopularMedicines() {
  const top = [...medicines].sort((a, b) => (sales.get(medicineProductId(b)) ?? 0) - (sales.get(medicineProductId(a)) ?? 0)).slice(0, 5);
  return (
    <section aria-labelledby="popular-medicine" className="space-y-4">
      <div className="flex items-end justify-between">
        <h2 id="popular-medicine" className="text-[26px]">Popular in Medicine</h2>
        <Link href="/medicine" className="text-sm font-semibold text-brand hover:underline">View all →</Link>
      </div>
      <div className="mc-row5">{top.map((m) => <MedicineCard key={m.id} medicine={m} />)}</div>
    </section>
  );
}
