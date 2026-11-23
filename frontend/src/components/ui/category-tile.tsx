import { Link } from "@/lib/view-transitions";
import { Photo } from "@/components/ui/photo";
import type { Category } from "@/types";
import "./category-tile.css";

/** 88px rounded-square category tile: the photo fills it, name below, product count muted. */
export function CategoryTile({ category }: { category: Category }) {
  return (
    <Link href={`/c/${category.slug}`} className="ct">
      <span className="ct-tile">
        <Photo src={category.image} alt="" fallbackFor={category.slug} sizes="96px" className="size-full" />
      </span>
      <span>
        <span className="ct-name block">{category.name}</span>
        <span className="ct-count block">{category.productCount} products</span>
      </span>
    </Link>
  );
}
