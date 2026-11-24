"use client";

import { useEffect } from "react";
import { MinimalChrome } from "@/components/errors/ClientChrome";
import { ServerErrorView } from "@/components/errors/ErrorViews";
import "./globals.css";

/**
 * Last resort: the root layout itself crashed, so there is no site header, footer or providers. This replaces the whole
 * document, so it brings its own <html>, theme and a slim logo bar.
 */
export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => console.error(error), [error]);
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <head>
        <title>Something went wrong · Freya Trading</title>
        <meta name="robots" content="noindex,nofollow" />
        <script dangerouslySetInnerHTML={{ __html: `try{var t=localStorage.getItem("freya-theme"),r=t==="light"||t==="dark"?t:t==="system"&&matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";document.documentElement.dataset.theme=r}catch(e){}` }} />
      </head>
      <body style={{ background: "var(--bg)", color: "var(--ink)", fontFamily: "system-ui, sans-serif" }} suppressHydrationWarning>
        <MinimalChrome>
          <ServerErrorView digest={error.digest ?? error.message} onRetry={reset} chrome={64} />
        </MinimalChrome>
      </body>
    </html>
  );
}
