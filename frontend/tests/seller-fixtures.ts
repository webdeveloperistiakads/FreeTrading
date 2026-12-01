import type { SellerOrderRow } from "@/lib/api/seller";

export const order = (over: Partial<SellerOrderRow> = {}): SellerOrderRow => ({
  number: "FT-100-A",
  status: "pending",
  status_label: "Order placed",
  placed_at: "2026-12-01T04:00:00Z",
  customer_name: "Nadia Rahman",
  area: "Dhanmondi",
  district: "Dhaka",
  item_count: 2,
  first_item_name: "Leather wallet",
  first_item_image_url: null,
  cod_amount_poisha: 131_000,
  cod_amount_display: "Tk 1,310",
  paid_online: false,
  ...over,
});
