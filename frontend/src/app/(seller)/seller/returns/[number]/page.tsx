import { SellerReturnsView } from "@/components/seller/ReturnViews";

export default async function Page({ params }: { params: Promise<{ number: string }> }) {
  const { number } = await params;
  return <SellerReturnsView openNumber={decodeURIComponent(number)} />;
}
