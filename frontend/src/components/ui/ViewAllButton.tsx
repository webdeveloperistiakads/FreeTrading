import { Link } from "@/lib/view-transitions";
import { ArrowRight } from "@phosphor-icons/react/ssr";
import { cn } from "@/lib/utils";
import "./view-all-button.css";

/**
 * The one "view all / see all / all categories" button. A pill with an orange arrow circle; on hover an orange gradient fills it
 * from left to right, the label turns white, the circle turns white and rotates to point up-right, and the arrow swaps.
 */
export function ViewAllButton({ href, label = "View all", size = "md", className, onClick }: { href: string; label?: string; size?: "md" | "sm"; className?: string; onClick?: () => void }) {
  return (
    <Link href={href} onClick={onClick} className={cn("vab", size === "sm" && "vab-sm", className)}>
      <span className="vab-fill" aria-hidden="true" />
      <span className="vab-label">{label}</span>
      <span className="vab-arrow" aria-hidden="true">
        <span className="vab-a1"><ArrowRight weight="bold" /></span>
        <span className="vab-a2"><ArrowRight weight="bold" /></span>
      </span>
    </Link>
  );
}
