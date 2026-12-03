/**
 * Staff sign in (two steps), the staff session and the step-up check. Staff do not use the customer
 * login: their session is a cookie of its own that goes to the staff addresses only.
 */
import { api, toApiError } from "./client";
import type { components } from "./schema";

export type StaffMe = components["schemas"]["StaffMeOut"];
export type AuthenticatorSetup = components["schemas"]["EnrolOut"];

async function send<T>(run: () => Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  const res = await run();
  if (res.data === undefined) throw toApiError(res.error, res.response.status);
  return res.data;
}

/** Step 1. Answers what comes next: the six digits, or setting the authenticator app up. */
export const staffSignIn = (identifier: string, password: string) =>
  send(() => api.POST("/api/v1/staff/auth/sign-in", { body: { identifier, password } }));
/** Step 2: six digits, or one recovery code (it has a dash). */
export const staffCode = (typed: string) =>
  send(() => api.POST("/api/v1/staff/auth/code", { body: typed.includes("-") ? { recovery_code: typed } : { code: typed } }));
export const startAuthenticator = () => send(() => api.POST("/api/v1/staff/auth/enrol/start"));
export const confirmAuthenticator = (code: string) => send(() => api.POST("/api/v1/staff/auth/enrol/confirm", { body: { code } }));
export const staffSignOut = () => send(() => api.POST("/api/v1/staff/auth/sign-out"));
export const staffMe = () => send(() => api.GET("/api/v1/admin/me"));
export const stepUp = (code: string) => send(() => api.POST("/api/v1/admin/step-up", { body: { code } }));
