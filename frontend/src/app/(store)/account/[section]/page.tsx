import { notFound } from "next/navigation";
import { InvoicesView } from "@/components/account/invoices-view";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/primitives";

const sections: Record<string, { title: string; body: string }> = {
  invoices: { title: "Invoices", body: "Your invoices appear here after you place an order." },
  returns: { title: "Returns & refunds", body: "Return requests and refund status will appear here. Refunds are paid within 10 days of an approved return." },
  reviews: { title: "My reviews", body: "Reviews you write for delivered orders will appear here." },
  addresses: { title: "Addresses", body: "Your saved delivery addresses will appear here." },
  vouchers: { title: "Vouchers", body: "Vouchers you can use at checkout will appear here. Try FREYA100 at checkout for a sample." },
  profile: { title: "Profile & security", body: "Your profile and sign-in settings come with real accounts in Phase 2." },
};

export function generateStaticParams() {
  return Object.keys(sections).map((section) => ({ section }));
}

export default async function AccountSectionPage({ params }: { params: Promise<{ section: string }> }) {
  const { section } = await params;
  if (section === "invoices") return <InvoicesView />;
  const s = sections[section];
  if (!s) notFound();
  return (
    <div className="space-y-6">
      <h1 className="text-[1.875rem] md:text-[2.25rem]">{s.title}</h1>
      <EmptyState title="Coming soon" body={s.body} action={<ButtonLink href="/account/orders" variant="outline">Back to my orders</ButtonLink>} />
    </div>
  );
}
