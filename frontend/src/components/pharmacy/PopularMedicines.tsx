"use client";

import { ViewAllButton } from "@/components/ui/ViewAllButton";
import { MedicineCard } from "@/components/pharmacy/MedicineCard";
import { medicines } from "@/mock/medicines";
import { salesRank, useMedicineProducts } from "@/lib/use-medicine-products";
import "./pharmacy.css";

/** "Popular in Medicine": the five best-selling medicines (the server's order) and a link to the shelf. */
export function PopularMedicines() {
  const rank = salesRank(useMedicineProducts());
  const top = [...medicines].sort((a, b) => rank(a.slug) - rank(b.slug)).slice(0, 5);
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
