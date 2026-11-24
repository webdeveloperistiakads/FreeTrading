"use client";

import Image from "next/image";
import type { KeyboardEvent, RefObject } from "react";
import { NotePencil, SlidersHorizontal, X } from "@/components/ui/icons";
import { ChatTab } from "@/components/ai/chat-tab";
import { AccountTab, CustomiseView, HistoryTab } from "@/components/ai/panels";
import { useAi } from "@/components/ai/ai-store";
import { cn } from "@/lib/utils";
import { LiquidButton } from "@/components/ui/LiquidButton";

const tabs = [
  ["chat", "Chat"],
  ["history", "History"],
  ["account", "Account"],
] as const;

const FOCUSABLE = 'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/** Header icon button with a tooltip (shows on hover and on keyboard focus). */
function IconButton({ label, onClick, children }: { label: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <LiquidButton type="button" variant="icon" bare size="none" onClick={onClick} aria-label={label} title={label} className="group size-9 [--text:rgb(255_255_255/0.9)]">
      {children}
      <span role="tooltip" className="pointer-events-none absolute right-0 top-full z-10 mt-1.5 whitespace-nowrap rounded-md bg-ink px-2 py-1 text-[0.6875rem] font-semibold text-surface opacity-0 shadow-float transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100">
        {label}
      </span>
    </LiquidButton>
  );
}

/**
 * The real chat modal. It is always in the DOM but parked off-screen (see useAiChatAnimation); it is moved to the centre
 * only when the paper animation has finished. Its size and position are set by the hook, not here.
 * `active` is true only while it is really open: then it is exposed to assistive tech, traps focus and handles Tab.
 */
export function AiModal({ modalRef, active, onClose }: { modalRef: RefObject<HTMLDivElement | null>; active: boolean; onClose: () => void }) {
  const { tab, setTab, customising, setCustomising, newChat, settings } = useAi();

  // Keep Tab inside the dialog.
  const trap = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key !== "Tab" || !active) return;
    const nodes = [...(modalRef.current?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? [])].filter((n) => n.offsetParent !== null);
    if (nodes.length === 0) return;
    const first = nodes[0]!;
    const last = nodes[nodes.length - 1]!;
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  };

  return (
    <div
      ref={modalRef}
      role="dialog"
      aria-modal="true"
      aria-label={settings.name}
      aria-hidden={!active}
      inert={!active}
      onKeyDown={trap}
      className="fixed z-[80] flex flex-col overflow-hidden bg-surface shadow-[0_30px_80px_-20px_rgb(0_0_0/0.55)]"
      style={{ left: -10000, top: 0, width: 440, height: 660, borderRadius: 24 }}
    >
      <header className="shrink-0 bg-slate p-4 text-white">
        <div className="flex items-center gap-3">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-white p-1">
            <Image src="/brand/favicon.png" alt="" width={32} height={32} />
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 whitespace-nowrap font-bold">
              <span className="truncate">{settings.name}</span>
              <span className="shrink-0 rounded bg-brand px-1.5 py-0.5 text-[0.625rem] font-bold">BETA</span>
            </div>
            <div className="flex items-center gap-1.5 whitespace-nowrap text-xs text-white/75">
              <span className="size-2 shrink-0 rounded-full bg-success" aria-hidden="true" />
              <span className="truncate">Online · Shopping assistant</span>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-0.5">
            <IconButton label="Customise" onClick={() => setCustomising(!customising)}>
              <SlidersHorizontal size="1.25rem" aria-hidden="true" />
            </IconButton>
            <IconButton label="New chat" onClick={newChat}>
              <NotePencil size="1.25rem" aria-hidden="true" />
            </IconButton>
            <LiquidButton type="button" variant="icon" size="none" data-ai-close onClick={onClose} aria-label="Close chat" className="size-9 [--base:rgb(255_255_255/0.15)] [--edge:transparent] [--text:#fff]">
              <X size="1.25rem" weight="bold" aria-hidden="true" />
            </LiquidButton>
          </div>
        </div>
        <div role="tablist" className="mt-3 flex gap-1 rounded-full bg-white/10 p-1">
          {tabs.map(([k, label]) => (
            <LiquidButton
              key={k}
              variant="soft"
              bare
              size="none"
              role="tab"
              aria-selected={tab === k && !customising}
              onClick={() => setTab(k)}
              className={cn("flex-1 rounded-full py-1.5 text-xs", tab === k && !customising ? "bg-surface [--text:var(--ink)]" : "[--text:rgb(255_255_255/0.8)]")}
            >
              {label}
            </LiquidButton>
          ))}
        </div>
      </header>
      <div className="min-h-0 flex-1">{customising ? <CustomiseView /> : tab === "chat" ? <ChatTab /> : tab === "history" ? <HistoryTab /> : <AccountTab />}</div>
      {/* Crumpled-paper texture used only by the CSS fallback (no WebGL). It fades out as the modal unfolds. */}
      <div data-paper-overlay aria-hidden="true" className="paper-texture pointer-events-none absolute inset-0 opacity-0" />
    </div>
  );
}
