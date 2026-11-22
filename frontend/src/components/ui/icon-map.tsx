import {
  Apple, Baby, BatteryCharging, BedDouble, BookOpen, Camera, CookingPot, Dumbbell, Headphones,
  Mic, Monitor, Package, Shirt, Smartphone, Sofa, Soup, Sparkles, Speaker, Wallet, Watch, Wind,
  Backpack, type LucideIcon,
} from "lucide-react";

const map: Record<string, LucideIcon> = {
  apple: Apple, baby: Baby, "battery-charging": BatteryCharging, bed: BedDouble, "book-open": BookOpen,
  camera: Camera, "cooking-pot": CookingPot, dumbbell: Dumbbell, headphones: Headphones, mic: Mic,
  monitor: Monitor, package: Package, shirt: Shirt, smartphone: Smartphone, sofa: Sofa, soup: Soup,
  sparkles: Sparkles, speaker: Speaker, wallet: Wallet, watch: Watch, wind: Wind, backpack: Backpack,
};

export function getIcon(key: string): LucideIcon {
  return map[key] ?? Package;
}

export const tintClass = {
  peach: "bg-tint-peach",
  sky: "bg-tint-sky",
  mint: "bg-tint-mint",
  lavender: "bg-tint-lavender",
  sand: "bg-tint-sand",
  pink: "bg-tint-pink",
} as const;
