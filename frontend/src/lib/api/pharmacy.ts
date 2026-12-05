/** Prescriptions: the customer's own, and the pharmacist's queue (backend Phase 7). */
import type { components } from "./schema";
import { api } from "./client";
import { send } from "./cart";

type S = components["schemas"];
export type Prescription = S["PrescriptionOut"];
export type PrescriptionDetail = S["PrescriptionDetail"];
export type PrescriptionStatus = Prescription["status"];
export type StaffPrescription = S["StaffPrescriptionRow"];
export type StaffPrescriptionDetail = S["StaffPrescriptionDetail"];

export const sendPrescription = (body: S["PrescriptionIn"]) => send(() => api.POST("/api/v1/prescriptions", { body }));
export const fetchPrescriptions = (cursor?: string) => send(() => api.GET("/api/v1/prescriptions", { params: { query: { cursor } } }));
export const fetchPrescription = (id: string) => send(() => api.GET("/api/v1/prescriptions/{prescription_id}", { params: { path: { prescription_id: id } } }));

export const fetchQueue = (status: PrescriptionStatus, cursor?: string) => send(() => api.GET("/api/v1/pharmacy/prescriptions", { params: { query: { status, cursor } } }));
export const fetchStaffPrescription = (id: string) => send(() => api.GET("/api/v1/pharmacy/prescriptions/{prescription_id}", { params: { path: { prescription_id: id } } }));
export const approvePrescription = (id: string, body: S["ApproveIn"]) => send(() => api.POST("/api/v1/pharmacy/prescriptions/{prescription_id}/approve", { params: { path: { prescription_id: id } }, body }));
export const rejectPrescription = (id: string, reason: string) => send(() => api.POST("/api/v1/pharmacy/prescriptions/{prescription_id}/reject", { params: { path: { prescription_id: id } }, body: { reason } }));
