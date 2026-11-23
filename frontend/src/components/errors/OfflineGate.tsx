"use client";

import { useEffect, useState } from "react";
import { MinimalChrome } from "@/components/errors/ClientChrome";
import { OfflineView } from "@/components/errors/ErrorViews";

/**
 * Covers the page with the offline screen while navigator.onLine is false, and reloads when the connection returns
 * (the reload is done by OfflineView). Starts as "online" so the server HTML and first client render match.
 */
export function OfflineGate() {
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    const sync = () => setOffline(!navigator.onLine);
    sync();
    window.addEventListener("offline", sync);
    window.addEventListener("online", sync);
    return () => {
      window.removeEventListener("offline", sync);
      window.removeEventListener("online", sync);
    };
  }, []);
  if (!offline) return null;
  return (
    <div role="alertdialog" aria-label="No internet connection" style={{ position: "fixed", inset: 0, zIndex: 9990, overflowY: "auto", background: "var(--bg)" }}>
      <MinimalChrome>
        <OfflineView chrome={64} />
      </MinimalChrome>
    </div>
  );
}
