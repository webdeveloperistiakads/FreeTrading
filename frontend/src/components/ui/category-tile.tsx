import { Link } from "@/lib/view-transitions";
import { Photo } from "@/components/ui/photo";
import { MedicineRender } from "@/components/pharmacy/MedicinePack";
import { medicines } from "@/mock/medicines";
import type { Category } from "@/types";
import "./category-tile.css";

/** 88px rounded-square category tile: the photo fills it, name below, product count muted. */
export function CategoryTile({ category }: { category: Category }) {
  return (
    <Link href={category.href ?? `/c/${category.slug}`} className="ct">
      <span className="ct-tile">
        {category.slug === "medicine" && !category.image ? (
          <span className="grid size-full place-items-center bg-gradient-to-b from-[#f3f4f6] to-[#e9ebef] p-1 dark:from-[#262a31] dark:to-[#1e2127]"><MedicineRender medicine={medicines[0]!} /></span>
        ) : (
          <Photo src={category.image} alt="" fallbackFor={category.slug} sizes="96px" className="size-full" />
        )}
      </span>
      <span>
        <span className="ct-name block">{category.name}</span>
        <span className="ct-count block">{category.productCount} products</span>
      </span>
    </Link>
  );
}
