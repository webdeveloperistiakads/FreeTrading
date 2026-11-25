/**
 * Typed HTTP client for the Freya backend (FastAPI). Types come from the backend's OpenAPI schema:
 * run `npm run api:types` with the backend running on NEXT_PUBLIC_API_URL to refresh schema.d.ts.
 * Cookies are sent on every call (credentials: "include"); tokens never touch localStorage.
 */
import createClient from "openapi-fetch";
import type { paths } from "./schema";

/**
 * Base URL of the backend. ON by default: while developing it is http://localhost:8010, so the real
 * API is used as soon as the backend runs (and the mock data is the fallback when it does not).
 * In production set NEXT_PUBLIC_API_URL. Setting it to an empty string turns the API off (mock only).
 */
const DEFAULT_API_URL = process.env.NODE_ENV === "production" ? "" : "http://localhost:8010";
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? DEFAULT_API_URL).replace(/\/$/, "");
export const apiEnabled = API_URL !== "";

export const api = createClient<paths>({ baseUrl: API_URL, credentials: "include" });

/** The backend's one error shape: { error: { code, message, details, request_id } }. */
export class ApiError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    public readonly status: number,
    public readonly requestId?: string | null,
  ) {
    super(message);
  }
}

export function toApiError(error: unknown, status: number): ApiError {
  const e = (error as { error?: { code?: string; message?: string; request_id?: string | null } } | undefined)?.error;
  return new ApiError(e?.code ?? "unknown_error", e?.message ?? "Something went wrong.", status, e?.request_id);
}
