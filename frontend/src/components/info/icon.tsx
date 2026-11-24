import type { Icon } from "@phosphor-icons/react";
import {
  ArrowUUpLeft, Package, Truck, CreditCard, UserCircle, ShieldCheck, Ticket, Storefront, MagnifyingGlass, SealCheck, ShoppingCart, ClipboardText,
  HandCoins, PhoneCall, Eye, Clock, Handshake, CalendarCheck, ChartLineUp, Scales, Wallet, Database, Lock, SlidersHorizontal, IdentificationCard,
  Star, Knife, Pill, FireSimple, SealWarning, EyeSlash, Gift, Lifebuoy, ChatCircleDots, WhatsappLogo, EnvelopeSimple, Phone, MapPin, Info, Check, X,
  CaretRight, CaretDown, Plus, DownloadSimple, BookOpen, Question, Lightning, Receipt, Headset, Warning, Eyeglasses, Camera, PaperPlaneTilt, Key,
  DeviceMobile, Hash, User, Fingerprint, ListBullets, ArrowRight,
} from "@phosphor-icons/react/ssr";

const map: Record<string, Icon> = {
  ArrowUUpLeft, Package, Truck, CreditCard, UserCircle, ShieldCheck, Ticket, Storefront, MagnifyingGlass, SealCheck, ShoppingCart, ClipboardText,
  HandCoins, PhoneCall, Eye, Clock, Handshake, CalendarCheck, ChartLineUp, Scales, Wallet, Database, Lock, SlidersHorizontal, IdentificationCard,
  Star, Knife, Pill, FireSimple, SealWarning, EyeSlash, Gift, Lifebuoy, ChatCircleDots, WhatsappLogo, EnvelopeSimple, Phone, MapPin, Info, Check, X,
  CaretRight, CaretDown, Plus, DownloadSimple, BookOpen, Question, Lightning, Receipt, Headset, Warning, Eyeglasses, Camera, PaperPlaneTilt, Key,
  DeviceMobile, Hash, User, Fingerprint, ListBullets, ArrowRight,
};

/** Phosphor icon by name (so content files can stay plain data). Regular weight. */
export function Ico({ name, size = 20, weight = "regular", className }: { name: string; size?: number | string; weight?: "regular" | "bold" | "fill"; className?: string }) {
  const C = map[name] ?? Question;
  return <C size={size} weight={weight} aria-hidden="true" className={className} />;
}
