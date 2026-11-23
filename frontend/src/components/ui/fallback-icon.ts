import { AppleLogo, Armchair, Backpack, Baby, Barbell, BookOpen, CookingPot, DeviceMobile, Headphones, Package, Pill, Sparkle, TShirt, Watch, type Icon } from "@/components/ui/icons";

/** Safety-net icon for a photo that fails to load, by category. Never visible when every photo exists. */
const byCategory: Record<string, Icon> = {
  electronics: Headphones,
  mobiles: DeviceMobile,
  fashion: TShirt,
  "bags-shoes": Backpack,
  "home-kitchen": CookingPot,
  furniture: Armchair,
  beauty: Sparkle,
  groceries: AppleLogo,
  watches: Watch,
  sports: Barbell,
  books: BookOpen,
  "baby-kids": Baby,
  medicine: Pill,
};
export const fallbackIcon = (categorySlug?: string): Icon => (categorySlug && byCategory[categorySlug]) || Package;
