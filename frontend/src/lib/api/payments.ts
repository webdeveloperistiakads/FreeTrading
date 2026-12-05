/**
 * Online payments (the server answers 404 while they are switched off). The server alone decides whether an order
 * is paid: nothing the browser or the payment page says is passed on.
 */
import type { components } from "./schema";
import { api } from "./client";
import { send } from "./cart";

export type OrderPayment = components["schemas"]["OrderPaymentOut"];
export type OnlineMethod = "bkash" | "nagad";

export const METHOD_NAMES: Record<"cod" | OnlineMethod, string> = { cod: "Cash on delivery", bkash: "bKash", nagad: "Nagad" };

/** Back from the payment page: the server asks the payment company what happened. */
export const checkPayment = (number: string) => send(() => api.POST("/api/v1/payments/{number}/return", { params: { path: { number } } }));

/** A new attempt; `redirect_url` is where to pay it. */
export const retryPayment = (number: string) => send(() => api.POST("/api/v1/payments/{number}/retry", { params: { path: { number } } }));

export const paymentPage = (number: string) => `/order/payment/${encodeURIComponent(number)}`;
