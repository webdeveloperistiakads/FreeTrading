/**
 * Where the staff panel is. The address is private and changeable, so it is not written here or
 * anywhere else in this code: the server hands it to the panel's own pages (AdminZone), and this
 * file only remembers it while one of them is open.
 */
type Zone = { base: string; api: string };

let zone: Zone = { base: "", api: "" };

export function setAdminZone(next: Zone) {
  zone = next;
}

export const adminBase = () => zone.base || "/";
export const adminLink = (page = "") => (page ? `${zone.base}/${page}` : adminBase());

/** Is the browser on a page of the staff panel just now? */
export function inAdminZone(): boolean {
  if (typeof window === "undefined" || !zone.base) return false;
  return location.pathname === zone.base || location.pathname.startsWith(`${zone.base}/`);
}

/**
 * The address to call instead of the backend's, for a call made on a staff page: staff reach the
 * backend through this site, at private addresses. null: not a staff call, leave it alone.
 */
export function adminCall(url: string): string | null {
  if (!inAdminZone()) return null;
  const { pathname, search } = new URL(url, location.origin);
  const door = /^\/api\/v1\/staff\/(.+)$/.exec(pathname);
  if (door) return `${location.origin}${zone.base}/gate/staff/${door[1]}${search}`;
  const kept = /^\/api\/v1\/((?:admin|pharmacy)\/.+|uploads\/(?:image-url|confirm))$/.exec(pathname);
  if (kept) return `${location.origin}${zone.api}/${kept[1]}${search}`;
  return null;
}
