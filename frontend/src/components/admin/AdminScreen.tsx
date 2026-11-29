"use client";

import { EmptyState } from "@/components/ui/primitives";
import { AdminLogin } from "./AdminLogin";
import { AdminShell } from "./AdminShell";
import { AdminReturn, AdminReturns, PrescriptionReview, Prescriptions, Reviews, TicketDesk, Tickets } from "./Care";
import { CategoriesAndBrands, ProductQueue, ProductReview } from "./Catalogue";
import { Banners, Pages, Vouchers } from "./Marketing";
import { AuditLog, Dashboard, Reports } from "./Overview";
import { OrderDetailView, OrderList, Payouts, Refunds, UserDetailView, UserList } from "./Sales";
import { Plans, SellerDetail, SellerList } from "./Sellers";
import { SmsLog } from "./SmsLog";
import { PaymentProblems, Payments } from "./Payments";

const LISTS: Record<string, React.ComponentType> = {
  "": Dashboard,
  reports: Reports,
  orders: OrderList,
  refunds: Refunds,
  users: UserList,
  products: ProductQueue,
  categories: CategoriesAndBrands,
  sellers: SellerList,
  plans: Plans,
  payouts: Payouts,
  vouchers: Vouchers,
  banners: Banners,
  pages: Pages,
  audit: AuditLog,
  sms: SmsLog,
  payments: Payments,
  "payment-problems": PaymentProblems,
  prescriptions: Prescriptions,
  returns: AdminReturns,
  reviews: Reviews,
  tickets: Tickets,
};
const DETAILS: Record<string, React.ComponentType<{ id: string }>> = {
  orders: ({ id }) => <OrderDetailView number={id} />,
  users: UserDetailView,
  products: ProductReview,
  sellers: SellerDetail,
  prescriptions: PrescriptionReview,
  returns: AdminReturn,
  tickets: TicketDesk,
};

/** Which admin screen an address shows. */
export function AdminScreen({ page, id }: { page: string; id?: string }) {
  if (page === "login" && !id) return <AdminLogin />;
  const List = LISTS[page];
  const Detail = DETAILS[page];
  return (
    <AdminShell page={page}>
      {id ? (Detail ? <Detail key={id} id={id} /> : <EmptyState title="Page not found" />) : List ? <List key={page} /> : <EmptyState title="Page not found" />}
    </AdminShell>
  );
}
