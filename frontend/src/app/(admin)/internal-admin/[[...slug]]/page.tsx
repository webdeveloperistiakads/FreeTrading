import { headers } from "next/headers";
import { notFound } from "next/navigation";
import { AdminLogin } from "@/components/admin/AdminLogin";
import { AdminScreen } from "@/components/admin/AdminScreen";
import { gateKey, PASS_HEADER, pagePass, VIEW_HEADER } from "@/lib/admin/front-door";

// Reached only through the private address: the middleware rewrites to here and says what to show.
export default async function Page({ params }: { params: Promise<{ slug?: string[] }> }) {
  const sent = await headers();
  const key = gateKey();
  if (!key || sent.get(PASS_HEADER) !== (await pagePass(key))) notFound();
  if (sent.get(VIEW_HEADER) === "signin") return <AdminLogin />;
  const { slug = [] } = await params;
  if (slug.length > 2) notFound();
  const [page = "", id] = slug;
  return <AdminScreen page={page} id={id ? decodeURIComponent(id) : undefined} />;
}
