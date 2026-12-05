import { notFound } from "next/navigation";
import { MyPrescriptions, MyReturns, MyReviews, MyTickets } from "@/components/account/care-views";
import { InvoicesView } from "@/components/account/invoices-view";
import { MyAddresses, MyProfile } from "@/components/account/profile-views";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/primitives";

const sections: Record<string, { title: string; body: string }> = {
  vouchers: { title: "Vouchers", body: "Have a voucher code? Type it at checkout and the price updates there." },
};

const live: Record<string, React.ComponentType> = {
  invoices: InvoicesView,
  returns: MyReturns,
  reviews: MyReviews,
  support: MyTickets,
  prescriptions: MyPrescriptions,
  addresses: MyAddresses,
  profile: MyProfile,
};

export function generateStaticParams() {
  return [...Object.keys(live), ...Object.keys(sections)].map((section) => ({ section }));
}

export default async function AccountSectionPage({ params }: { params: Promise<{ section: string }> }) {
  const { section } = await params;
  const View = live[section];
  if (View) return <View />;
  const s = sections[section];
  if (!s) notFound();
  return (
    <div className="space-y-6">
      <h1 className="text-[1.875rem] md:text-[2.25rem]">{s.title}</h1>
      <EmptyState title="Vouchers work at checkout" body={s.body} action={<ButtonLink href="/account/orders" variant="outline">Back to my orders</ButtonLink>} />
    </div>
  );
}
