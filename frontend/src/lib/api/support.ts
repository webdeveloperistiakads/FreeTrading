/** Support tickets: the Contact form, my tickets and the staff desk (backend Phase 7). */
import type { components } from "./schema";
import { api } from "./client";
import { send } from "./cart";
import { putWithProgress } from "./upload";

type S = components["schemas"];
export type Ticket = S["TicketOut"];
export type TicketThread = S["TicketThread"];
export type TicketStatus = Ticket["status"];
export type TicketInput = S["TicketIn"];
export type StaffTicket = S["StaffTicketOut"];
export type StaffTicketThread = S["StaffTicketThread"];
export type StaffMember = S["StaffMember"];

export const TICKET_STATUS: Record<TicketStatus, string> = { open: "Open", waiting_customer: "Waiting for you", resolved: "Resolved", closed: "Closed" };

export const openTicket = (body: TicketInput) => send(() => api.POST("/api/v1/support/tickets", { body }));
export const fetchTickets = (cursor?: string) => send(() => api.GET("/api/v1/support/tickets", { params: { query: { cursor } } }));
export const fetchThread = (number: string) => send(() => api.GET("/api/v1/support/tickets/{number}/messages", { params: { path: { number } } }));
export const replyToTicket = (number: string, body: string) => send(() => api.POST("/api/v1/support/tickets/{number}/messages", { params: { path: { number } }, body: { body } }));

export async function uploadTicketPhoto(file: File): Promise<string> {
  const link = await send(() => api.POST("/api/v1/support/upload-url", { body: { content_type: file.type as "image/jpeg", size_bytes: file.size } }));
  await putWithProgress(link, file);
  return link.key;
}

const at = (number: string) => ({ params: { path: { number } } });
export const fetchStaffTickets = (query: { status?: TicketStatus; assigned_to?: string; q?: string; cursor?: string }) => send(() => api.GET("/api/v1/admin/tickets", { params: { query } }));
export const fetchTicketStaff = () => send(() => api.GET("/api/v1/admin/ticket-staff"));
export const fetchStaffTicket = (number: string) => send(() => api.GET("/api/v1/admin/tickets/{number}", at(number)));
export const staffReply = (number: string, body: string) => send(() => api.POST("/api/v1/admin/tickets/{number}/reply", { ...at(number), body: { body } }));
export const assignTicket = (number: string, assignee: string | null) => send(() => api.POST("/api/v1/admin/tickets/{number}/assign", { ...at(number), body: { assignee_id: assignee } }));
export const setTicketStatus = (number: string, status: TicketStatus) => send(() => api.POST("/api/v1/admin/tickets/{number}/status", { ...at(number), body: { status } }));
