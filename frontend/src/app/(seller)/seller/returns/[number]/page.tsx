import { SellerReturnView } from "@/components/seller/CareViews";

export default async function Page({ params }: { params: Promise<{ number: string }> }) {
  const { number } = await params;
  return <SellerReturnView number={decodeURIComponent(number)} />;
}
