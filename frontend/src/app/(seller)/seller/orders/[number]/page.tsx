import { SellerOrdersView } from "@/components/seller/OrderViews";

export default async function Page({ params }: { params: Promise<{ number: string }> }) {
  const { number } = await params;
  return <SellerOrdersView openNumber={decodeURIComponent(number)} />;
}
