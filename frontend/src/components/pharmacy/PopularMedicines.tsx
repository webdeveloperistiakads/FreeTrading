import { ViewAllButton } from "@/components/ui/ViewAllButton";
import { Link } from "@/lib/view-transitions";
import { MedicineCard } from "@/components/pharmacy/MedicineCard";
import { medicineProducts, medicines } from "@/mock/medicines";
import "./pharmacy.css";

const sales = new Map(medicineProducts.map((p) => [p.slug, p.reviewCount]));

/** "Popular in Medicine": the five best-selling medicines and a link to the whole shelf. */
export function PopularMedicines() {
  const top = [...medicines].sort((a, b) => (sales.get(b.slug) ?? 0) - (sales.get(a.slug) ?? 0)).slice(0, 5);
  return (
    <section aria-labelledby="popular-medicine" className="space-y-4">
      <div className="flex items-end justify-between">
        <h2 id="popular-medicine" className="text-[1.625rem]">Popular in Medicine</h2>
        <ViewAllButton href="/medicine" />
      </div>
      <div className="mc-row5">{top.map((m) => <MedicineCard key={m.id} medicine={m} />)}</div>
    </section>
  );
}
