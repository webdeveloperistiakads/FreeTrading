/** Wishlist, reviews and product questions (backend Phase 7). */
import type { components } from "./schema";
import { api } from "./client";
import { send } from "./cart";
import { mapCard, toPath } from "./catalog";
import { putWithProgress } from "./upload";

type S = components["schemas"];
export type ReviewPage = S["ReviewPage"];
export type ProductReview = S["ReviewOut"];
export type MyReview = S["MyReviewOut"];
export type StaffReview = S["StaffReviewOut"];
export type ReviewableItem = S["ReviewableItem"];
export type ReviewSort = "newest" | "helpful" | "rating";
export type ProductQuestion = S["QuestionOut"];
export type ShopQuestion = S["ShopQuestionOut"];

export const emptyReviews = (): ReviewPage => ({ items: [], next_cursor: null, summary: { average: 0, count: 0, stars: {} } });

/** Public pictures of the site itself are served by the site. */
const withPaths = <T extends { photo_urls: string[] }>(r: T): T => ({ ...r, photo_urls: r.photo_urls.map((u) => toPath(u) ?? u) });

/* ---------------------------------------------------------------- wishlist */
const wishlist = (w: S["WishlistOut"]) => ({ ids: w.product_ids, products: w.items.map(mapCard) });
export const fetchWishlist = async () => wishlist(await send(() => api.GET("/api/v1/wishlist")));
export const addToWishlist = async (productId: string) => wishlist(await send(() => api.POST("/api/v1/wishlist", { body: { product_id: productId } })));
export const removeFromWishlist = async (productId: string) => wishlist(await send(() => api.DELETE("/api/v1/wishlist/{product_id}", { params: { path: { product_id: productId } } })));

/* ---------------------------------------------------------------- reviews */
export async function fetchProductReviews(productId: string, query: { sort?: ReviewSort; with_photos?: boolean; cursor?: string; limit?: number } = {}): Promise<ReviewPage> {
  const page = await send(() => api.GET("/api/v1/products/{product_id}/reviews", { params: { path: { product_id: productId }, query } }));
  return { ...page, items: page.items.map(withPaths) };
}
export const markHelpful = (reviewId: string) => send(() => api.POST("/api/v1/reviews/{review_id}/helpful", { params: { path: { review_id: reviewId } } }));
export const writeReview = (productId: string, body: S["ReviewIn"]) => send(() => api.POST("/api/v1/products/{product_id}/reviews", { params: { path: { product_id: productId } }, body }));
export const fetchReviewable = () => send(() => api.GET("/api/v1/reviews/reviewable"));
export async function fetchMyReviews(cursor?: string) {
  const page = await send(() => api.GET("/api/v1/reviews/mine", { params: { query: { cursor } } }));
  return { ...page, items: page.items.map(withPaths) };
}

export async function uploadReviewPhoto(file: File, onProgress?: (percent: number) => void): Promise<string> {
  const link = await send(() => api.POST("/api/v1/reviews/upload-url", { body: { content_type: file.type as "image/jpeg", size_bytes: file.size } }));
  await putWithProgress(link, file, onProgress);
  return (await send(() => api.POST("/api/v1/reviews/photos", { body: { key: link.key } }))).photo_key;
}

/* ---------------------------------------------------------------- questions */
export const fetchQuestions = (productId: string, cursor?: string) => send(() => api.GET("/api/v1/products/{product_id}/questions", { params: { path: { product_id: productId }, query: { cursor } } }));
export const askQuestion = (productId: string, body: string) => send(() => api.POST("/api/v1/products/{product_id}/questions", { params: { path: { product_id: productId } }, body: { body } }));

/* ---------------------------------------------------------------- Seller Center */
export async function fetchShopReviews(unanswered: boolean, cursor?: string) {
  const page = await send(() => api.GET("/api/v1/seller/reviews", { params: { query: { unanswered, cursor } } }));
  return { ...page, items: page.items.map(withPaths) };
}
export const replyToReview = (reviewId: string, text: string) => send(() => api.POST("/api/v1/seller/reviews/{review_id}/reply", { params: { path: { review_id: reviewId } }, body: { text } }));
export const fetchShopQuestions = (unanswered: boolean, cursor?: string) => send(() => api.GET("/api/v1/seller/questions", { params: { query: { unanswered, cursor } } }));
export const answerQuestion = (questionId: string, text: string) => send(() => api.POST("/api/v1/seller/questions/{question_id}/answer", { params: { path: { question_id: questionId } }, body: { text } }));

/* ---------------------------------------------------------------- staff */
export async function fetchStaffReviews(hidden: boolean | undefined, cursor?: string) {
  const page = await send(() => api.GET("/api/v1/admin/reviews", { params: { query: { hidden, cursor } } }));
  return { ...page, items: page.items.map(withPaths) };
}
export const hideReview = (reviewId: string, reason: string) => send(() => api.POST("/api/v1/admin/reviews/{review_id}/hide", { params: { path: { review_id: reviewId } }, body: { reason } }));
export const showReview = (reviewId: string) => send(() => api.POST("/api/v1/admin/reviews/{review_id}/show", { params: { path: { review_id: reviewId } } }));
