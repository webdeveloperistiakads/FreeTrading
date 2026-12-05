/**
 * Admin panel calls (backend Phase 6). Every failure is thrown as an ApiError with the server's plain
 * message. Support accounts may read orders, users and refunds; the server refuses everything else.
 */
import type { components } from "./schema";
import { adminCall } from "@/config/admin";
import { api, API_URL, ApiError } from "./client";
import { send } from "./cart";
import { done } from "./seller";
import { newIdempotencyKey } from "@/lib/place-order";

type S = components["schemas"];
export type ShopRow = S["AdminShopRow"];
export type ShopDetail = S["AdminShopDetail"];
export type ShopStatus = "pending_kyc" | "in_review" | "active" | "suspended" | "rejected";
export type ProductRow = S["AdminProductRow"];
export type ProductDetail = S["SellerProductOut"];
export type OrderRow = S["AdminOrderRow"];
export type OrderView = S["AdminOrderDetail"];
export type ParcelStatus = S["AdminMoveIn"]["status"];
export type Refund = S["RefundOut"];
export type RefundInput = S["RefundIn"];
export type Payout = S["PayoutOut"];
export type Plan = S["PlanOut"];
export type PlanInput = S["PlanIn"];
export type Balance = S["BalanceOut"];
export type LedgerEntry = S["LedgerEntryOut"];
export type Coupon = S["CouponAdminOut"];
export type CouponInput = S["CouponIn"];
export type FlashSale = S["FlashSaleAdminOut"];
export type FlashSaleInput = S["FlashSaleIn"];
export type Banner = S["BannerAdminOut"];
export type BannerInput = S["BannerIn"];
export type Section = S["SectionAdminOut"];
export type SectionInput = S["SectionIn"];
export type PageRow = S["PageSummary"];
export type PageText = S["PageOut"];
export type Category = S["CategoryAdminOut"];
export type CategoryInput = S["CategoryAdminIn"];
export type Brand = S["BrandAdminOut"];
export type UserRow = S["AdminUserRow"];
export type UserDetail = S["AdminUserDetail"];
export type AssignableRole = S["RolesIn"]["roles"][number];
export type AuditRow = S["AuditLogOut"];
export type SmsRow = S["SmsMessageOut"];
export type SmsStatus = SmsRow["status"];
export type SmsSummary = S["SmsSummary"];
export type Report = S["ReportSummary"];

const key = () => ({ "Idempotency-Key": newIdempotencyKey() });

/* ---------------------------------------------------------------- shops and plans */
export const listShops = (status?: ShopStatus, q?: string, cursor?: string) =>
  send(() => api.GET("/api/v1/admin/sellers", { params: { query: { status, q: q || undefined, cursor, limit: 20 } } }));
const shop = (id: string) => ({ params: { path: { seller_id: id } } });
export const getShop = (id: string) => send(() => api.GET("/api/v1/admin/sellers/{seller_id}", shop(id)));
export const approveShop = (id: string) => send(() => api.POST("/api/v1/admin/sellers/{seller_id}/approve", shop(id)));
export const rejectShop = (id: string, reason: string) => send(() => api.POST("/api/v1/admin/sellers/{seller_id}/reject", { ...shop(id), body: { reason } }));
export const suspendShop = (id: string, reason: string) => send(() => api.POST("/api/v1/admin/sellers/{seller_id}/suspend", { ...shop(id), body: { reason } }));
export const reactivateShop = (id: string) => send(() => api.POST("/api/v1/admin/sellers/{seller_id}/reactivate", shop(id)));
export const verifyAccount = (id: string, accountId: string) =>
  send(() => api.POST("/api/v1/admin/sellers/{seller_id}/payout-accounts/{account_id}/verify", { params: { path: { seller_id: id, account_id: accountId } } }));
export const setCommission = (id: string, commission_bps: number | null) =>
  send(() => api.PUT("/api/v1/admin/sellers/{seller_id}/commission", { ...shop(id), body: { commission_bps } }));
export const shopBalance = (id: string) => send(() => api.GET("/api/v1/admin/sellers/{seller_id}/balance", shop(id)));
export const shopLedger = (id: string, cursor?: string) =>
  send(() => api.GET("/api/v1/admin/sellers/{seller_id}/ledger", { params: { path: { seller_id: id }, query: { cursor, limit: 20 } } }));
export const adjustBalance = (id: string, amount_poisha: number, note: string) =>
  send(() => api.POST("/api/v1/admin/sellers/{seller_id}/adjustments", { params: { path: { seller_id: id }, header: key() }, body: { amount_poisha, note } }));
export const listPlans = () => send(() => api.GET("/api/v1/admin/plans"));
export const savePlan = (body: PlanInput, id?: string) =>
  id ? send(() => api.PUT("/api/v1/admin/plans/{plan_id}", { params: { path: { plan_id: id } }, body })) : send(() => api.POST("/api/v1/admin/plans", { body }));
export const retirePlan = (id: string) => done(() => api.DELETE("/api/v1/admin/plans/{plan_id}", { params: { path: { plan_id: id } } }));

/* ---------------------------------------------------------------- products, categories, brands */
export const listProducts = (status: ProductDetail["status"] | undefined, q?: string, cursor?: string) =>
  send(() => api.GET("/api/v1/admin/products", { params: { query: { status, q: q || undefined, cursor, limit: 20 } } }));
const product = (id: string) => ({ params: { path: { product_id: id } } });
export const getProduct = (id: string) => send(() => api.GET("/api/v1/admin/products/{product_id}", product(id)));
export const approveProduct = (id: string) => send(() => api.POST("/api/v1/admin/products/{product_id}/approve", product(id)));
export const rejectProduct = (id: string, reason: string) => send(() => api.POST("/api/v1/admin/products/{product_id}/reject", { ...product(id), body: { reason } }));
export const archiveProduct = (id: string) => send(() => api.POST("/api/v1/admin/products/{product_id}/archive", product(id)));
export const listCategories = () => send(() => api.GET("/api/v1/admin/categories"));
export const saveCategory = (body: CategoryInput, id?: string) =>
  id ? send(() => api.PUT("/api/v1/admin/categories/{category_id}", { params: { path: { category_id: id } }, body })) : send(() => api.POST("/api/v1/admin/categories", { body }));
export const removeCategory = (id: string) => done(() => api.DELETE("/api/v1/admin/categories/{category_id}", { params: { path: { category_id: id } } }));
export const listBrands = () => send(() => api.GET("/api/v1/admin/brands"));
export const saveBrand = (body: S["BrandAdminIn"], id?: string) =>
  id ? send(() => api.PUT("/api/v1/admin/brands/{brand_id}", { params: { path: { brand_id: id } }, body })) : send(() => api.POST("/api/v1/admin/brands", { body }));
export const removeBrand = (id: string) => done(() => api.DELETE("/api/v1/admin/brands/{brand_id}", { params: { path: { brand_id: id } } }));

/* ---------------------------------------------------------------- orders, refunds, payouts */
export const listOrders = (status: S["AdminOrderRow"]["status"] | undefined, q?: string, cursor?: string) =>
  send(() => api.GET("/api/v1/admin/orders", { params: { query: { status, q: q || undefined, cursor, limit: 20 } } }));
export const getOrder = (number: string) => send(() => api.GET("/api/v1/admin/orders/{number}", { params: { path: { number } } }));
export const cancelOrder = (number: string, reason: string, seller_order_number?: string) =>
  send(() => api.POST("/api/v1/admin/orders/{number}/cancel", { params: { path: { number } }, body: { reason, seller_order_number } }));
export const moveParcel = (number: string, status: ParcelStatus, note: string) =>
  send(() => api.POST("/api/v1/admin/seller-orders/{number}/status", { params: { path: { number } }, body: { status, note } }));
export const listRefunds = (status?: Refund["status"], cursor?: string) =>
  send(() => api.GET("/api/v1/admin/refunds", { params: { query: { status, cursor, limit: 20 } } }));
export const createRefund = (body: RefundInput) => send(() => api.POST("/api/v1/admin/refunds", { params: { header: key() }, body }));
const refund = (id: string) => ({ params: { path: { refund_id: id } } });
/** Without a reference for an order paid online: the payment company sends the money. */
export const processRefund = (id: string, reference: string | null) => send(() => api.POST("/api/v1/admin/refunds/{refund_id}/process", { ...refund(id), body: { reference } }));
export const cancelRefund = (id: string, reason: string) => send(() => api.POST("/api/v1/admin/refunds/{refund_id}/cancel", { ...refund(id), body: { reason } }));
export const listPayouts = (status?: Payout["status"], cursor?: string) =>
  send(() => api.GET("/api/v1/admin/payouts", { params: { query: { status, cursor, limit: 20 } } }));
export const runPayouts = () => send(() => api.POST("/api/v1/admin/payouts/run"));
const payout = (id: string) => ({ params: { path: { payout_id: id } } });
export const payoutProcessing = (id: string) => send(() => api.POST("/api/v1/admin/payouts/{payout_id}/processing", payout(id)));
export const payoutPaid = (id: string, reference: string) => send(() => api.POST("/api/v1/admin/payouts/{payout_id}/paid", { ...payout(id), body: { reference } }));
export const payoutFailed = (id: string, reason: string) => send(() => api.POST("/api/v1/admin/payouts/{payout_id}/failed", { ...payout(id), body: { reason } }));

/* ---------------------------------------------------------------- marketing and pages */
export const listCoupons = () => send(() => api.GET("/api/v1/admin/coupons"));
export const saveCoupon = (body: CouponInput, id?: string) =>
  id ? send(() => api.PUT("/api/v1/admin/coupons/{coupon_id}", { params: { path: { coupon_id: id } }, body })) : send(() => api.POST("/api/v1/admin/coupons", { body }));
export const stopCoupon = (id: string) => done(() => api.DELETE("/api/v1/admin/coupons/{coupon_id}", { params: { path: { coupon_id: id } } }));
export const listSales = () => send(() => api.GET("/api/v1/admin/flash-sales"));
export const saveSale = (body: FlashSaleInput, id?: string) =>
  id ? send(() => api.PUT("/api/v1/admin/flash-sales/{sale_id}", { params: { path: { sale_id: id } }, body })) : send(() => api.POST("/api/v1/admin/flash-sales", { body }));
export const stopSale = (id: string) => done(() => api.DELETE("/api/v1/admin/flash-sales/{sale_id}", { params: { path: { sale_id: id } } }));
export const listBanners = () => send(() => api.GET("/api/v1/admin/banners"));
export const saveBanner = (body: BannerInput, id?: string) =>
  id ? send(() => api.PUT("/api/v1/admin/banners/{banner_id}", { params: { path: { banner_id: id } }, body })) : send(() => api.POST("/api/v1/admin/banners", { body }));
export const removeBanner = (id: string) => done(() => api.DELETE("/api/v1/admin/banners/{banner_id}", { params: { path: { banner_id: id } } }));
export const listSections = () => send(() => api.GET("/api/v1/admin/home-sections"));
export const saveSection = (body: SectionInput, id?: string) =>
  id ? send(() => api.PUT("/api/v1/admin/home-sections/{section_id}", { params: { path: { section_id: id } }, body })) : send(() => api.POST("/api/v1/admin/home-sections", { body }));
export const removeSection = (id: string) => done(() => api.DELETE("/api/v1/admin/home-sections/{section_id}", { params: { path: { section_id: id } } }));
export const listPages = () => send(() => api.GET("/api/v1/admin/pages"));
/** Page names may contain a slash (seller/login): it is sent encoded and the server reads it back. */
export const getPage = (slug: string) => send(() => api.GET("/api/v1/admin/pages/{slug}", { params: { path: { slug } } }));
export const savePage = (slug: string, body: S["PageEditIn"]) => send(() => api.PUT("/api/v1/admin/pages/{slug}", { params: { path: { slug } }, body }));

/* ---------------------------------------------------------------- people, log, reports */
export const listUsers = (q?: string, cursor?: string) => send(() => api.GET("/api/v1/admin/users", { params: { query: { q: q || undefined, cursor, limit: 20 } } }));
const user = (id: string) => ({ params: { path: { user_id: id } } });
export const getUser = (id: string) => send(() => api.GET("/api/v1/admin/users/{user_id}", user(id)));
export const blockUser = (id: string) => send(() => api.POST("/api/v1/admin/users/{user_id}/block", user(id)));
export const unblockUser = (id: string) => send(() => api.POST("/api/v1/admin/users/{user_id}/unblock", user(id)));
export const resetSessions = (id: string) => send(() => api.POST("/api/v1/admin/users/{user_id}/reset-sessions", user(id)));
export const setRoles = (id: string, roles: AssignableRole[]) => send(() => api.PUT("/api/v1/admin/users/{user_id}/roles", { ...user(id), body: { roles } }));
export const listAudit = (filters: { entity_type?: string; action?: string; from?: string; to?: string }, cursor?: string) =>
  send(() => api.GET("/api/v1/admin/audit-logs", { params: { query: { ...filters, cursor, limit: 30 } } }));
export const getReport = (from?: string, to?: string) => send(() => api.GET("/api/v1/admin/reports/summary", { params: { query: { from, to } } }));

/** Saves a CSV export. */
export async function downloadCsv(name: "orders" | "ledger", from?: string, to?: string): Promise<void> {
  const query = new URLSearchParams();
  if (from) query.set("from", from);
  if (to) query.set("to", to);
  const written = `${API_URL}/api/v1/admin/reports/${name}.csv?${query}`;
  const res = await fetch(adminCall(written) ?? written, { credentials: "include" });
  if (!res.ok) throw new ApiError("export_failed", "The export could not be made. Please try again.", res.status);
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = `freya-${name}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/* ---------------------------------------------------------------- the SMS log (admins) */
export const listSms = (status?: SmsStatus, cursor?: string) =>
  send(() => api.GET("/api/v1/admin/sms-messages", { params: { query: { status, cursor, limit: 20 } } }));
export const smsSummary = () => send(() => api.GET("/api/v1/admin/sms-messages/summary"));

/* online payments */
export type PaymentRow = S["AdminPaymentOut"];
export type PaymentProblem = S["ProblemOut"];
export type ProblemStatus = PaymentProblem["status"];
export const listPayments = (status?: PaymentRow["status"], cursor?: string) =>
  send(() => api.GET("/api/v1/admin/payments", { params: { query: { status, cursor, limit: 20 } } }));
export const listPaymentProblems = (status?: ProblemStatus, cursor?: string) =>
  send(() => api.GET("/api/v1/admin/payment-problems", { params: { query: { status, cursor, limit: 20 } } }));
export const reconcilePayments = () => send(() => api.POST("/api/v1/admin/payments/reconcile"));
export const reviewProblem = (id: string, note: string) =>
  send(() => api.POST("/api/v1/admin/payment-problems/{problem_id}/reviewed", { params: { path: { problem_id: id } }, body: { note } }));
export const refundProblem = (id: string) =>
  send(() => api.POST("/api/v1/admin/payment-problems/{problem_id}/refund", { params: { path: { problem_id: id } } }));
