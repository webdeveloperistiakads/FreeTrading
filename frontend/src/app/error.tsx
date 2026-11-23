"use client";

import { useEffect } from "react";
import { ClientChrome } from "@/components/errors/ClientChrome";
import { ServerErrorView } from "@/components/errors/ErrorViews";

/** Unexpected crash inside a page. Shows the 500 screen with an error reference built from the digest. */
export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
    document.title = "Something went wrong · Freya Trading";
    const meta = document.createElement("meta");
    meta.name = "robots";
    meta.content = "noindex,nofollow";
    document.head.appendChild(meta);
    return () => meta.remove();
  }, [error]);
  return (
    <ClientChrome>
      <ServerErrorView digest={error.digest ?? error.message} onRetry={reset} />
    </ClientChrome>
  );
}
