/** Returns: the customer's, the shop's and the admin's (backend Phase 7). */
import type { components } from "./schema";
import { api } from "./client";
import { send } from "./cart";
import { putWithProgress } from "./upload";

type S = components["schemas"];
export type Return = S["ReturnOut"];
export type ReturnDetail = S["ReturnDetail"];
export type ReturnStatus = Return["status"];
export type ReturnReason = Return["reason"];
export type ReturnableItem = S["ReturnableItem"];
export type ReturnInput = S["ReturnIn"];

export const REASONS: Record<ReturnReason, string> = {
  damaged: "It arrived damaged",
  wrong_item: "Wrong item",
  not_as_described: "Not as described",
  size_issue: "Size does not fit",
  changed_mind: "I changed my mind",
};
/** These need at least one photo. */
export const NEEDS_PHOTOS: ReturnReason[] = ["damaged", "wrong_item"];

export const fetchReturnable = () => send(() => api.GET("/api/v1/returns/returnable"));
export const fetchReturns = (cursor?: string) => send(() => api.GET("/api/v1/returns", { params: { query: { cursor } } }));
export const fetchReturn = (number: string) => send(() => api.GET("/api/v1/returns/{number}", { params: { path: { number } } }));
export const requestReturn = (body: ReturnInput, key: string) => send(() => api.POST("/api/v1/returns", { params: { header: { "Idempotency-Key": key } }, body }));

export async function uploadReturnPhoto(file: File, onProgress?: (percent: number) => void): Promise<string> {
  const link = await send(() => api.POST("/api/v1/returns/upload-url", { body: { content_type: file.type as "image/jpeg", size_bytes: file.size } }));
  await putWithProgress(link, file, onProgress);
  return link.key;
}

const at = (number: string) => ({ params: { path: { number } } });
export const fetchReturnSummary = () => send(() => api.GET("/api/v1/seller/returns/summary"));
export const fetchShopReturns = (status?: ReturnStatus, cursor?: string) => send(() => api.GET("/api/v1/seller/returns", { params: { query: { status, cursor } } }));
export const fetchShopReturn = (number: string) => send(() => api.GET("/api/v1/seller/returns/{number}", at(number)));
export const approveShopReturn = (number: string) => send(() => api.POST("/api/v1/seller/returns/{number}/approve", at(number)));
export const rejectShopReturn = (number: string, reason: string) => send(() => api.POST("/api/v1/seller/returns/{number}/reject", { ...at(number), body: { reason } }));
export const bookReturnPickup = (number: string) => send(() => api.POST("/api/v1/seller/returns/{number}/book-pickup", at(number)));
export const receiveShopReturn = (number: string) => send(() => api.POST("/api/v1/seller/returns/{number}/received", at(number)));

export const fetchAdminReturns = (query: { status?: ReturnStatus; overdue?: boolean; cursor?: string }) => send(() => api.GET("/api/v1/admin/returns", { params: { query } }));
export const fetchAdminReturn = (number: string) => send(() => api.GET("/api/v1/admin/returns/{number}", at(number)));
export const approveAdminReturn = (number: string) => send(() => api.POST("/api/v1/admin/returns/{number}/approve", at(number)));
export const rejectAdminReturn = (number: string, reason: string) => send(() => api.POST("/api/v1/admin/returns/{number}/reject", { ...at(number), body: { reason } }));
export const receiveAdminReturn = (number: string) => send(() => api.POST("/api/v1/admin/returns/{number}/received", at(number)));
