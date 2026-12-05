/** What the checkout page and the landing page share when they turn a typed address into an order. */
import { createAddress, listAddresses, type AddressOut } from "@/lib/api/cart";
import type { District } from "@/types";

/** Any typed, pasted or autofilled form (+8801712345678, 8801712345678, 01712345678, 1712345678) becomes 01712345678. */
export function normalizeBdPhone(raw: string): string {
  let d = raw.replace(/\D/g, "");
  if (d.startsWith("880")) d = d.slice(3);
  if (d.startsWith("0")) d = d.slice(1);
  d = d.slice(0, 10);
  return d ? "0" + d : "";
}

/** One value per page load: sending it again never places a second order. */
export const newIdempotencyKey = () =>
  globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;

export interface TypedAddress {
  name: string;
  phone: string;
  area: string;
  address: string;
}

/** The saved address that is exactly what was typed, or a new one. */
export async function addressIdFor(v: TypedAddress, district: District): Promise<string> {
  const upazila = district.upazilaIds?.[v.area] ?? null;
  const name = v.name.trim().replace(/\s+/g, " ");
  const line = v.address.trim();
  const same = (a: AddressOut) =>
    a.recipient_name === name && normalizeBdPhone(a.phone) === v.phone && a.district_id === district.id &&
    (a.upazila_id ?? null) === upazila && a.area === v.area && a.address_line === line;
  const found = (await listAddresses()).find(same);
  if (found) return found.id;
  const made = await createAddress({
    label: "Home",
    recipient_name: name,
    phone: v.phone,
    division_id: district.divisionId!,
    district_id: district.id!,
    upazila_id: upazila,
    area: v.area,
    address_line: line,
    is_default: false,
  });
  return made.id;
}
