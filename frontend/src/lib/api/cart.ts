/**
 * Cart and checkout calls (backend Phase 4). The UI works in taka; the API speaks poisha, so amounts
 * are converted here. Every failure is thrown as an ApiError with the server's plain message.
 */
import type { CartItem } from "@/types";
import type { components } from "./schema";
import { api, apiEnabled, ApiError, toApiError } from "./client";
import { toPath } from "./catalog";

type CartOut = components["schemas"]["CartOut"];
export type QuoteOut = components["schemas"]["QuoteOut"];
export type QuoteIn = components["schemas"]["QuoteIn"];
export type PlaceIn = components["schemas"]["PlaceIn"];
export type PlaceOut = components["schemas"]["PlaceOut"];
export type AddressOut = components["schemas"]["AddressOut"];
export type AddressIn = components["schemas"]["AddressIn"];

const taka = (poisha: number) => poisha / 100;

/** openapi-fetch answer -> data, or a thrown ApiError (also when the server cannot be reached). */
export async function send<T>(run: () => Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  if (!apiEnabled) throw new ApiError("api_off", "Ordering needs the Freya server, which is not set up here.", 503);
  let res;
  try {
    res = await run();
  } catch {
    throw new ApiError("network", "We could not reach Freya. Check your connection and try again.", 0);
  }
  if (res.error !== undefined || res.data === undefined) throw toApiError(res.error, res.response.status);
  return res.data;
}

export function toCartItems(cart: CartOut): CartItem[] {
  return cart.groups.flatMap((group) =>
    group.items.map((i) => ({
      productId: i.product_id,
      variantId: i.variant_id,
      qty: i.qty,
      line: {
        itemId: i.id,
        title: i.product_name,
        slug: i.product_slug,
        variantName: i.variant_name,
        image: toPath(i.image_url),
        price: taka(i.unit_price_poisha),
        maxQty: i.max_qty,
        needsPrescription: i.needs_prescription,
        warnings: i.warnings,
        sellerSlug: group.seller_slug,
        sellerName: group.seller_name,
      },
    })),
  );
}

export const fetchCart = async () => toCartItems(await send(() => api.GET("/api/v1/cart")));
export const addCartItem = async (variantId: string, qty: number) =>
  toCartItems(await send(() => api.POST("/api/v1/cart/items", { body: { variant_id: variantId, qty } })));
export const updateCartItem = async (itemId: string, qty: number) =>
  toCartItems(await send(() => api.PATCH("/api/v1/cart/items/{item_id}", { params: { path: { item_id: itemId } }, body: { qty } })));
export const removeCartItem = async (itemId: string) =>
  toCartItems(await send(() => api.DELETE("/api/v1/cart/items/{item_id}", { params: { path: { item_id: itemId } } })));
export const clearCart = async () => toCartItems(await send(() => api.DELETE("/api/v1/cart")));

export const quoteCheckout = (body: QuoteIn) => send(() => api.POST("/api/v1/checkout/quote", { body }));

/** The same key never places a second order, however often it is sent. */
export const placeCheckoutOrder = (body: PlaceIn, idempotencyKey: string) =>
  send(() => api.POST("/api/v1/checkout/place", { body, params: { header: { "Idempotency-Key": idempotencyKey } } }));

export const listAddresses = () => send(() => api.GET("/api/v1/me/addresses"));
export const createAddress = (body: AddressIn) => send(() => api.POST("/api/v1/me/addresses", { body }));
