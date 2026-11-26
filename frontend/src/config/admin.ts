/**
 * Where the staff panel lives. It is deliberately not /admin: set NEXT_PUBLIC_ADMIN_PATH to a name of
 * your own before going live. Knowing the address gives nothing away: every call needs a staff login.
 */
const raw = (process.env.NEXT_PUBLIC_ADMIN_PATH ?? "").replace(/^\/+|\/+$/g, "");
export const ADMIN_PATH = `/${/^[a-z0-9-]{4,60}$/.test(raw) ? raw : "staff-desk"}`;
/** The folder the pages really live in. Asking for it directly gives "not found" (see middleware). */
export const ADMIN_ROUTE = "/internal-admin";
export const adminLink = (page = "") => (page ? `${ADMIN_PATH}/${page}` : ADMIN_PATH);
