import type { Metadata } from "next";
import { headers } from "next/headers";
import { AdminZone } from "@/components/admin/AdminZone";
import { API_HEADER, BASE_HEADER } from "@/lib/admin/front-door";

export const metadata: Metadata = { title: "Admin panel", robots: { index: false, follow: false } };

export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  const sent = await headers();
  return (
    <AdminZone base={sent.get(BASE_HEADER) ?? ""} api={sent.get(API_HEADER) ?? ""}>
      {children}
    </AdminZone>
  );
}
