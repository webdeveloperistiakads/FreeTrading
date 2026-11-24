/**
 * Single place for icons (Phosphor). Components import from here so the icon set can change in one file.
 * UI chrome (header, buttons, inputs, nav): weight "regular", 20px.
 * Feature tiles: <FeatureIcon> = duotone, brand orange, inside a soft rounded-square tile.
 */
import type { Icon, IconProps } from "@phosphor-icons/react";
import { ArrowRight as PhArrowRight, CaretLeft as PhCaretLeft, CaretRight as PhCaretRight } from "@phosphor-icons/react/ssr"; // type only, erased at build (the runtime entry uses React context)
import { cn } from "@/lib/utils";

export {
  ArrowCounterClockwise,
  ArrowUp,
  EnvelopeSimple,
  CaretDown,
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
  NotePencil,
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

/**
 * Arrows carry the "lq-arrow" class: inside a LiquidButton they nudge 4px in their direction on hover (see globals.css).
 * Outside a button they behave like any other icon.
 */
export const ArrowRight = (props: IconProps) => <PhArrowRight {...props} className={cn("lq-arrow", props.className)} />;
export const CaretRight = (props: IconProps) => <PhCaretRight {...props} className={cn("lq-arrow", props.className)} />;
export const CaretLeft = (props: IconProps) => <PhCaretLeft {...props} className={cn("lq-arrow-left", props.className)} />;

/** Duotone icon in a soft rounded-square tile (44px, radius 12px). */
export function FeatureIcon({ icon: IconComp, size = 26, className }: { icon: Icon; size?: number | string; className?: string }) {
  return (
    <span className={cn("flex size-11 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-brand", className)}>
      <IconComp size={size} weight="duotone" aria-hidden="true" />
    </span>
  );
}

export {
  ShoppingBagOpen,
  Headphones,
  DeviceMobile,
  TShirt,
  Backpack,
  CookingPot,
  Armchair,
  Sparkle,
  AppleLogo,
  Watch,
  Barbell,
  BookOpen,
  Baby,
} from "@phosphor-icons/react/ssr";

export { DotsThree, SignOut, SquaresFour, House, Bell, Copy, ArrowClockwise, Drop, Buildings, GlobeHemisphereEast, CaretDown as ChevronDown, Printer, DownloadSimple, CalendarBlank, Money as MoneyBill, Pill, Thermometer, CloudRain, Heartbeat, Smiley, UploadSimple, FileText, ArrowUpRight, Fire, ShoppingCart, WhatsappLogo, Phone as PhoneIcon, FacebookLogo, InstagramLogo, YoutubeLogo } from "@phosphor-icons/react/ssr";
