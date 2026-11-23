import { notFound, redirect } from "next/navigation";

/** Old link style /order/success?o=ID1,ID2 now goes to /order/success/ID1. */
export default async function OldOrderSuccess({ searchParams }: { searchParams: Promise<{ o?: string }> }) {
  const { o } = await searchParams;
  const first = (o ?? "").split(",").filter(Boolean)[0];
  if (!first) notFound();
  redirect(`/order/success/${encodeURIComponent(first)}`);
}
