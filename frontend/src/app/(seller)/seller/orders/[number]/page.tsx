import { SellerOrderView } from "@/components/seller/OrderViews";

export default async function Page({ params }: { params: Promise<{ number: string }> }) {
  const { number } = await params;
  return <SellerOrderView number={decodeURIComponent(number)} />;
}
