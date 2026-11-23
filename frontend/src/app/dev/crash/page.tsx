import { notFound } from "next/navigation";

export const dynamic = "force-dynamic";

/** Development only: throws on purpose so the real 500 page (app/error.tsx) can be checked. */
export default function Crash() {
  if (process.env.NODE_ENV === "production") notFound();
  throw new Error("Deliberate crash from /dev/crash");
}
