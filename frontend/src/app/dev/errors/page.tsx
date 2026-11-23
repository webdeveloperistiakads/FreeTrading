import { notFound } from "next/navigation";
import { DevErrors } from "@/components/errors/DevErrors";
import { getProducts } from "@/lib/api";

export const metadata = { title: "Dev: error pages", robots: { index: false } };

/** Development only: every error state with a switcher, like the design file. ?s=404|500|offline|maintenance|gone */
export default async function DevErrorsPage() {
  if (process.env.NODE_ENV === "production") notFound();
  const similar = await getProducts({ filters: { category: "beauty" }, sort: "best", pageSize: 12 });
  return <DevErrors similar={similar.items.filter((x) => x.images?.length)} />;
}
