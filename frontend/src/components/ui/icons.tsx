/**
 * Single place for icons (Phosphor). Components import from here so the icon set can change in one file.
 * UI chrome (header, buttons, inputs, nav): weight "regular", 20px.
 * Feature tiles: <FeatureIcon> = duotone, brand orange, inside a soft rounded-square tile.
 */
import type { Icon } from "@phosphor-icons/react"; // type only, erased at build (the runtime entry uses React context)
import { cn } from "@/lib/utils";

export {
  ArrowCounterClockwise,
  ArrowRight,
  CaretDown,
  CaretLeft,
  CaretRight,
  Camera,
  ChatCircleDots,
  Check,
  Image as GalleryIcon,
  Heart,
  Hourglass,
  Lightning,
  List,
  LockSimple,
  MagnifyingGlass,
  Moon,
  MapPin,
  Minus,
  Money,
  PaperPlaneTilt,
  Phone,
  Play,
  Plus,
  SealCheck,
  ShieldCheck,
  ShoppingCartSimple,
  SlidersHorizontal,
  Star,
  Sun,
  Trash,
  Truck,
  UserCircle,
  X,
  Package,
  Receipt,
  Storefront,
  Gift,
  Question,
  Info,
  WarningCircle,
  CheckCircle,
} from "@phosphor-icons/react/ssr";

export type { Icon };

/** Duotone icon in a soft rounded-square tile (44px, radius 12px). */
export function FeatureIcon({ icon: IconComp, size = 26, className }: { icon: Icon; size?: number; className?: string }) {
  return (
    <span className={cn("flex size-11 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-brand", className)}>
      <IconComp size={size} weight="duotone" aria-hidden="true" />
    </span>
  );
}
