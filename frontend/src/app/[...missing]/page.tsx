/**
 * Every address that no page answers (two parts or more; one part is (store)/[page]) gets the usual
 * "not found" page, drawn anew for each request.
 *
 * Left to itself Next keeps ONE copy of that page for all such addresses and, when it refreshes it
 * (the root layout reads the site info every minute), writes the address of whoever asked into it.
 * The next visitor then received somebody else's address; if that somebody had opened a page under
 * the staff panel's private path, the path was handed to strangers. Do not remove or cache this.
 */
import { notFound } from "next/navigation";

export const dynamic = "force-dynamic";

export default function Missing(): never {
  notFound();
}
