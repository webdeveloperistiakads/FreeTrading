"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { useFirstName } from "@/lib/auth/useFirstName";
import { useAi } from "@/components/ai/ai-store";
import { AiLauncher } from "@/components/ai/AiLauncher";
import { AiModal } from "@/components/ai/AiModal";
import { PaperTransition, type PaperHandle } from "@/components/ai/PaperTransition";
import { useAiChatAnimation } from "@/components/ai/useAiChatAnimation";
import { X } from "@/components/ui/icons";
import { LiquidButton } from "@/components/ui/LiquidButton";

/**
 * Floating Freya AI shopping assistant (scripted replies, see askAssistant in lib/api).
 *
 * Opening: the launcher fires its icon at the centre of the screen, the icon becomes a crumpled paper ball, and the ball
 * unfolds into the chat modal. Closing (X button or Esc only) is the same in reverse. See useAiChatAnimation.
 * The backdrop does NOT close the chat: clicking it just nudges the modal.
 */
export function FreyaAI() {
  const path = usePathname();
  const { greetingDismissed, dismissGreeting, settings } = useAi();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  const anchorRef = useRef<HTMLDivElement>(null);
  const launcherRef = useRef<HTMLDivElement>(null);
  const iconRef = useRef<HTMLSpanElement>(null);
  const puffRef = useRef<HTMLSpanElement>(null);
  const modalRef = useRef<HTMLDivElement>(null);
  const backdropRef = useRef<HTMLDivElement>(null);
  const paperRef = useRef<PaperHandle>(null);

  const first = useFirstName();
  const signedIn = first !== "there";
  const { phase, open, close, nudge, warm } = useAiChatAnimation({ anchorRef, launcherRef, iconRef, puffRef, modalRef, backdropRef, paperRef });

  // "Chat with us" buttons on the info pages fire ft-open-chat; if the widget was not loaded yet, they leave a flag.
  useEffect(() => {
    if (!mounted) return;
    const w = window as Window & { __ftChatWanted?: boolean };
    const go = () => { w.__ftChatWanted = false; void open(); };
    if (w.__ftChatWanted) go();
    window.addEventListener("ft-open-chat", go);
    return () => window.removeEventListener("ft-open-chat", go);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mounted]);

  if (!mounted || path.startsWith("/checkout") || path.startsWith("/order") || path.startsWith("/lp/")) return null;

  return (
    <>
      {/* Dims and blurs the page. Clicking it does not close the chat. */}
      <div ref={backdropRef} aria-hidden="true" onClick={nudge} className="fixed inset-0 z-[70] bg-overlay/45 backdrop-blur-[6px]" style={{ display: "none", opacity: 0 }} />
      <PaperTransition ref={paperRef} />
      <AiModal modalRef={modalRef} active={phase === "open"} onClose={() => void close()} />

      <div className="fixed bottom-4 right-4 z-40 flex flex-col items-end gap-3 max-sm:bottom-20">
        {phase === "idle" && !greetingDismissed && (
          <div className="relative max-w-[16.25rem] rounded-card bg-surface p-4 shadow-float">
            <LiquidButton type="button" variant="icon" bare size="none" onClick={dismissGreeting} aria-label="Dismiss" className="absolute right-1.5 top-1.5 size-7 [--text:var(--muted)]">
              <X size="0.875rem" />
            </LiquidButton>
            <p className="font-bold">{signedIn ? `Welcome back, ${first}!` : "Hi there!"}</p>
            <p className="mt-1 text-[0.8125rem] text-muted">Tell me what you&apos;re looking for and your budget, and I&apos;ll find matching products.</p>
            <LiquidButton
              type="button"
              variant="primary"
              size="none"
              onClick={() => {
                dismissGreeting();
                void open();
              }}
              className="mt-3 w-full py-2 text-sm"
            >
              Start chat
            </LiquidButton>
          </div>
        )}
        <AiLauncher name={settings.name} onOpen={() => void open()} onWarm={warm} launcherRef={launcherRef} iconRef={iconRef} puffRef={puffRef} anchorRef={anchorRef} />
      </div>
    </>
  );
}
