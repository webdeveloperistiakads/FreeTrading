/**
 * Seller Center calls (backend Phase 5). Every failure is thrown as an ApiError with the server's
 * plain message. Money is poisha here, as the API sends it; the screens show the `*_display` texts.
 */
import type { components } from "./schema";
import { api, ApiError } from "./client";
import { send } from "./cart";

type S = components["schemas"];
export type Shop = S["ShopOut"];
export type ShopUpdate = S["ShopUpdateIn"];
export type Kyc = S["KycOut"];
export type KycSave = S["KycIn"];
export type KycContentType = S["KycUploadUrlIn"]["content_type"];
export type PayoutAccount = S["PayoutAccountOut"];
export type PayoutInput = S["PayoutAccountIn"];
export type Member = S["MemberOut"];
export type Permissions = S["Permissions"];
export type SellerNotification = S["SellerNotificationOut"];
export type ProductSummary = S["SellerProductSummary"];
export type SellerProduct = S["SellerProductOut"];
export type SellerVariant = S["SellerVariantOut"];
export type ProductInput = S["SellerProductIn"];
export type ProductChange = S["SellerProductUpdateIn"];
export type VariantInput = S["SellerVariantIn"];
export type VariantChange = S["SellerVariantUpdateIn"];
export type InventoryItem = S["InventoryItem"];
export type SellerOrderRow = S["SellerOrderSummary"];
export type SellerOrderDetail = S["SellerOrderDetail"];
export type SellerStats = S["SellerStats"];
export type Courier = S["BookCourierIn"]["courier"];
export type ProductStatus = ProductSummary["status"];
export type ParcelStatus = SellerOrderRow["status"];
export type Balance = S["BalanceOut"];
export type LedgerEntry = S["LedgerEntryOut"];
export type EntryType = LedgerEntry["type"];
export type Payout = S["PayoutOut"];
export type MyPlans = S["MyPlansOut"];
export type Plan = S["PlanOut"];

/** For answers without a body (204). */
export async function done(run: () => Promise<{ error?: unknown; response: Response }>): Promise<void> {
  await send(async () => {
    const res = await run();
    return { data: res.error === undefined ? true : undefined, error: res.error, response: res.response };
  });
}

/* ---------------------------------------------------------------- shop */
export const registerShop = (body: S["RegisterIn"]) => send(() => api.POST("/api/v1/seller/register", { body }));
export const fetchShop = () => send(() => api.GET("/api/v1/seller/shop"));
export const updateShop = (body: ShopUpdate) => send(() => api.PATCH("/api/v1/seller/shop", { body }));
export const fetchSellerNotifications = () => send(() => api.GET("/api/v1/seller/notifications"));
export const fetchSellerStats = () => send(() => api.GET("/api/v1/seller/stats"));

/* ---------------------------------------------------------------- documents and pictures */
export const fetchKyc = () => send(() => api.GET("/api/v1/seller/kyc"));
export const saveKyc = (body: KycSave) => send(() => api.PUT("/api/v1/seller/kyc", { body }));
export const submitKyc = () => send(() => api.POST("/api/v1/seller/kyc/submit"));

/** PUT a file to the signed link the server gave. */
async function putFile(url: string, headers: Record<string, string>, file: File): Promise<void> {
  let ok = false;
  try {
    ok = (await fetch(url, { method: "PUT", headers, body: file })).ok;
  } catch {
    ok = false;
  }
  if (!ok) throw new ApiError("upload_failed", "The file could not be uploaded. Please try again.", 0);
}

/** Uploads a shop document to private storage and returns its key. */
export async function uploadDocument(file: File): Promise<string> {
  const link = await send(() => api.POST("/api/v1/seller/kyc/upload-url", { body: { content_type: file.type as KycContentType, size_bytes: file.size } }));
  await putFile(link.upload_url, link.headers, file);
  return link.key;
}

/** Uploads a picture; the returned key is then attached to a product (or used as the shop logo). */
async function uploadPicture(file: File): Promise<string> {
  const link = await send(() => api.POST("/api/v1/uploads/image-url", { body: { content_type: file.type as "image/jpeg", size_bytes: file.size } }));
  await putFile(link.upload_url, link.headers, file);
  return link.key;
}

export async function uploadShopLogo(file: File): Promise<Shop> {
  const key = await uploadPicture(file);
  const made = await send(() => api.POST("/api/v1/uploads/confirm", { body: { key, alt: "Shop logo" } }));
  const shop = await updateShop({ logo_key: made.main_key });
  if (shop.logo_url) await pictureReady(shop.logo_url);
  return shop;
}

/** The server resizes a picture in the background: wait (at most 10 s) until it can be shown. */
async function pictureReady(url: string): Promise<void> {
  for (let i = 0; i < 20; i++) {
    const loaded = await new Promise<boolean>((resolve) => {
      const image = new Image();
      image.onload = () => resolve(true);
      image.onerror = () => resolve(false);
      image.src = url;
    });
    if (loaded) return;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
}

export async function addProductPicture(productId: string, file: File): Promise<void> {
  const key = await uploadPicture(file);
  await send(() => api.POST("/api/v1/seller/products/{product_id}/images", { params: { path: { product_id: productId } }, body: { key, alt: "" } }));
}

/* ---------------------------------------------------------------- payout accounts and team */
export const listPayoutAccounts = () => send(() => api.GET("/api/v1/seller/payout-accounts"));
export const addPayoutAccount = (body: PayoutInput) => send(() => api.POST("/api/v1/seller/payout-accounts", { body }));
export const changePayoutAccount = (id: string, body: PayoutInput) =>
  send(() => api.PATCH("/api/v1/seller/payout-accounts/{account_id}", { params: { path: { account_id: id } }, body }));
export const removePayoutAccount = (id: string) =>
  done(() => api.DELETE("/api/v1/seller/payout-accounts/{account_id}", { params: { path: { account_id: id } } }));
export const listMembers = () => send(() => api.GET("/api/v1/seller/members"));
export const addMember = (phone: string, permissions: Permissions) => send(() => api.POST("/api/v1/seller/members", { body: { phone, permissions } }));
export const removeMember = (id: string) => done(() => api.DELETE("/api/v1/seller/members/{member_id}", { params: { path: { member_id: id } } }));

/* ---------------------------------------------------------------- products and stock */
export const listProducts = (status?: ProductStatus, cursor?: string) =>
  send(() => api.GET("/api/v1/seller/products", { params: { query: { status, cursor, limit: 20 } } }));
const product = (id: string) => ({ params: { path: { product_id: id } } });
export const fetchSellerProduct = (id: string) => send(() => api.GET("/api/v1/seller/products/{product_id}", product(id)));
export const createProduct = (body: ProductInput) => send(() => api.POST("/api/v1/seller/products", { body }));
export const changeProduct = (id: string, body: ProductChange) => send(() => api.PATCH("/api/v1/seller/products/{product_id}", { ...product(id), body }));
export const deleteProduct = (id: string) => done(() => api.DELETE("/api/v1/seller/products/{product_id}", product(id)));
export const submitProduct = (id: string) => send(() => api.POST("/api/v1/seller/products/{product_id}/submit", product(id)));
export const addVariant = (id: string, body: VariantInput) => send(() => api.POST("/api/v1/seller/products/{product_id}/variants", { ...product(id), body }));
export const changeVariant = (id: string, variantId: string, body: VariantChange) =>
  send(() => api.PATCH("/api/v1/seller/products/{product_id}/variants/{variant_id}", { params: { path: { product_id: id, variant_id: variantId } }, body }));
/** Puts every picture of the product in this order; the first is the cover. */
export const orderPictures = (id: string, imageIds: string[]) =>
  send(() => api.PUT("/api/v1/seller/products/{product_id}/images/order", { ...product(id), body: { image_ids: imageIds } }));
export const removePicture = (id: string, imageId: string) =>
  send(() => api.DELETE("/api/v1/seller/products/{product_id}/images/{image_id}", { params: { path: { product_id: id, image_id: imageId } } }));
export const listInventory = (cursor?: string) => send(() => api.GET("/api/v1/seller/inventory", { params: { query: { cursor, limit: 30 } } }));
export const setStock = (variantId: string, stock: number, reason: "manual" | "restock") =>
  send(() => api.PATCH("/api/v1/seller/inventory/{variant_id}", { params: { path: { variant_id: variantId } }, body: { stock, reason } }));

/* ---------------------------------------------------------------- orders */
/** `statuses`: any of these (a group of the screen's pills); `q`: words in the order number or the customer's name. The server does both. */
export const listSellerOrders = (opts: { statuses?: readonly ParcelStatus[]; q?: string; cursor?: string; limit?: number } = {}) =>
  send(() => api.GET("/api/v1/seller/orders", { params: { query: { status: opts.statuses?.length ? [...opts.statuses] : undefined, q: opts.q || undefined, cursor: opts.cursor, limit: opts.limit ?? 20 } } }));
const parcel = (number: string) => ({ params: { path: { number } } });
export const fetchSellerOrder = (number: string) => send(() => api.GET("/api/v1/seller/orders/{number}", parcel(number)));
export const confirmOrder = (number: string) => send(() => api.POST("/api/v1/seller/orders/{number}/confirm", parcel(number)));
export const packOrder = (number: string) => send(() => api.POST("/api/v1/seller/orders/{number}/pack", parcel(number)));
export const cancelSellerOrder = (number: string, reason: string) =>
  send(() => api.POST("/api/v1/seller/orders/{number}/cancel", { ...parcel(number), body: { reason } }));
export const bookCourier = (number: string, body: S["BookCourierIn"]) =>
  send(() => api.POST("/api/v1/seller/orders/{number}/book-courier", { ...parcel(number), body }));

/** Saves the parcel label PDF (a link that works for 5 minutes). */
export async function downloadLabel(number: string): Promise<void> {
  const link = await send(() => api.GET("/api/v1/seller/orders/{number}/label", parcel(number)));
  const a = document.createElement("a");
  a.href = link.url;
  a.download = `Freya-Label-${number}.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

/** Saves a PDF the server makes for this request. */
function savePdf(file: Blob, name: string): void {
  const url = URL.createObjectURL(file);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  // the browser reads the file after the click returns
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export async function downloadPackingSlip(number: string): Promise<void> {
  const file = await send(() => api.GET("/api/v1/seller/orders/{number}/packing-slip", { ...parcel(number), parseAs: "blob" }));
  savePdf(file as Blob, `Freya-Packing-slip-${number}.pdf`);
}

export async function downloadStatement(payout: { id: string; run_date: string }): Promise<void> {
  const file = await send(() => api.GET("/api/v1/seller/payouts/{payout_id}/statement", { params: { path: { payout_id: payout.id } }, parseAs: "blob" }));
  savePdf(file as Blob, `Freya-Statement-${payout.run_date}.pdf`);
}

/* ---------------------------------------------------------------- money and plans */
export const fetchBalance = () => send(() => api.GET("/api/v1/seller/balance"));
export const fetchLedger = (type?: EntryType, cursor?: string) =>
  send(() => api.GET("/api/v1/seller/ledger", { params: { query: { type, cursor, limit: 20 } } }));
export const fetchPayouts = (cursor?: string) => send(() => api.GET("/api/v1/seller/payouts", { params: { query: { cursor, limit: 20 } } }));
export const fetchMyPlans = () => send(() => api.GET("/api/v1/seller/plans"));
export const subscribeToPlan = (plan_id: string) => send(() => api.POST("/api/v1/seller/subscription", { body: { plan_id } }));
