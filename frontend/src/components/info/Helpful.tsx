"use client";

import { useState } from "react";
import { ThumbsDown, ThumbsUp } from "@phosphor-icons/react";

/** "Was this article helpful?" with Yes / No buttons (mock: the answer is not stored yet). */
export function Helpful() {
  const [answer, setAnswer] = useState<"yes" | "no" | null>(null);
  return (
    <div className="i-card flex flex-wrap items-center justify-between gap-3 !p-4" role="group" aria-label="Was this article helpful?">
      <b className="text-[0.9375rem]">{answer ? "Thanks for your feedback." : "Was this article helpful?"}</b>
      {!answer && (
        <div className="flex gap-2">
          <button type="button" className="i-chip hover:border-brand" onClick={() => setAnswer("yes")}><ThumbsUp size="1rem" aria-hidden="true" />Yes</button>
          <button type="button" className="i-chip hover:border-brand" onClick={() => setAnswer("no")}><ThumbsDown size="1rem" aria-hidden="true" />No</button>
        </div>
      )}
    </div>
  );
}
