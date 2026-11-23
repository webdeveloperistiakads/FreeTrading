import type { Metadata } from "next";
import { CartView } from "@/components/cart/cart-view";

export const metadata: Metadata = { title: "My cart", description: "Review your items, delivery and total. Pay when it arrives." };

export default function CartPage() {
  return <CartView />;
}
