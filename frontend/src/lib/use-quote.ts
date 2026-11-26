"use client";

import { useEffect, useState } from "react";
import { quoteCheckout, type QuoteIn, type QuoteOut } from "@/lib/api/cart";

/**
 * The server's price for the ticked cart lines. Asked again (a moment later) whenever the request or
 * `version` (the cart's contents) changes. `quote` is null while the answer is not there yet.
 */
export function useQuote(request: QuoteIn | null, version: string) {
  const key = request ? JSON.stringify(request) + version : "";
  const [answer, setAnswer] = useState<{ key: string; quote: QuoteOut | null; error: string | null } | null>(null);
  const [round, setRound] = useState(0);

  useEffect(() => {
    if (!key || !request) return;
    let live = true;
    const timer = setTimeout(() => {
      quoteCheckout(request).then(
        (quote) => live && setAnswer({ key, quote, error: null }),
        (e: Error) => live && setAnswer({ key, quote: null, error: e.message }),
      );
    }, 250);
    return () => {
      live = false;
      clearTimeout(timer);
    };
    // `key` stands for the request
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, round]);

  const current = answer && answer.key === key ? answer : null;
  return {
    quote: current?.quote ?? null,
    error: current?.error ?? null,
    loading: Boolean(key) && !current,
    /** Use a quote the server already sent (with a "total changed" answer). */
    replace: (quote: QuoteOut) => setAnswer({ key, quote, error: null }),
    refresh: () => setRound((n) => n + 1),
  };
}
