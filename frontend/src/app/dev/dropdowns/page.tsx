import { notFound } from "next/navigation";
import { DevDropdowns } from "@/components/ui/dropdown/DevDropdowns";
import { getDistricts } from "@/lib/api";

export const metadata = { title: "Dev: dropdown system", robots: { index: false } };

/** Development only: every dropdown component in both themes, with a ×4 slow-motion switch. */
export default async function DevDropdownsPage() {
  if (process.env.NODE_ENV === "production") notFound();
  const districts = await getDistricts();
  return <DevDropdowns districts={districts.map((d) => ({ name: d.name, dhaka: d.isDhakaCity }))} />;
}
