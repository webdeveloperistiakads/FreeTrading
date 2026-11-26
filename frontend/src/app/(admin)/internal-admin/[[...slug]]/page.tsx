import { notFound } from "next/navigation";
import { AdminScreen } from "@/components/admin/AdminScreen";

// Reached through the private path (see middleware and config/admin.ts).
export default async function Page({ params }: { params: Promise<{ slug?: string[] }> }) {
  const { slug = [] } = await params;
  if (slug.length > 2) notFound();
  const [page = "", id] = slug;
  return <AdminScreen page={page} id={id ? decodeURIComponent(id) : undefined} />;
}
