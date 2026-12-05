/** My account: profile, password, logged in devices and saved addresses (backend Phase 2). */
import type { components } from "./schema";
import { api, toApiError } from "./client";
import { send } from "./cart";

type S = components["schemas"];
export type Me = S["MeOut"];
export type Device = S["SessionOut"];

export const fetchMe = () => send(() => api.GET("/api/v1/me"));
export const saveProfile = (body: S["UpdateMeIn"]) => send(() => api.PATCH("/api/v1/me", { body }));
export const changePassword = (body: S["ChangePasswordIn"]) => send(() => api.POST("/api/v1/me/password", { body }));
export const fetchDevices = () => send(() => api.GET("/api/v1/me/sessions"));

/** Calls that answer "204 No Content": only a failure carries a body. */
async function done(run: () => Promise<{ error?: unknown; response: Response }>): Promise<void> {
  const { error, response } = await run();
  if (!response.ok) throw toApiError(error, response.status);
}

export const endDevice = (id: string) => done(() => api.DELETE("/api/v1/me/sessions/{session_id}", { params: { path: { session_id: id } } }));

const at = (id: string) => ({ params: { path: { address_id: id } } });
export const updateAddress = (id: string, body: S["AddressUpdateIn"]) => send(() => api.PATCH("/api/v1/me/addresses/{address_id}", { ...at(id), body }));
export const deleteAddress = (id: string) => done(() => api.DELETE("/api/v1/me/addresses/{address_id}", at(id)));
export const makeDefaultAddress = (id: string) => send(() => api.POST("/api/v1/me/addresses/{address_id}/default", at(id)));
