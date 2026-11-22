"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { MOCK_USER } from "@/lib/api";
import { useAi } from "@/components/ai/ai-store";
import { ChatTab } from "@/components/ai/chat-tab";
import { AccountTab, CustomiseView, HistoryTab } from "@/components/ai/panels";
import { X } from "@/components/ui/icons";
import { cn } from "@/lib/utils";
import Image from "next/image";

const tabs = [["chat", "Chat"], ["history", "History"], ["account", "Account"]] as const;

/** Floating Freya AI shopping assistant (scripted replies, see askAssistant in lib/api). */
export function FreyaAI() {
  const path = usePathname();
  const { open, setOpen, greetingDismissed, dismissGreeting, tab, setTab, customising, setCustomising, newChat, settings } = useAi();
  const reduce = useReducedMotion();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  if (!mounted || path.startsWith("/checkout") || path.startsWith("/order") || path.startsWith("/lp/")) return null;
  const first = MOCK_USER.name.split(" ")[0];

  return (
    <div className="fixed bottom-4 right-4 z-40 flex flex-col items-end gap-3 max-sm:bottom-20" style={{ ["--ai" as string]: settings.accent }}>
      <AnimatePresence>
      {open && (
        <motion.section
          key="panel"
          aria-label={settings.name}
          initial={reduce ? { opacity: 0 } : { opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1, transition: reduce ? { duration: 0.1 } : { type: "spring", stiffness: 380, damping: 28 } }}
          exit={{ opacity: 0, scale: reduce ? 1 : 0.9, transition: { duration: 0.18 } }}
          style={{ transformOrigin: "bottom right" }}
          className="fixed inset-0 z-50 flex flex-col overflow-hidden bg-surface sm:static sm:h-[600px] sm:w-[380px] sm:rounded-hero sm:shadow-float"
        >
          <header className="bg-slate p-4 text-white">
            <div className="flex items-center gap-3">
              <span className="flex size-10 items-center justify-center rounded-full bg-white p-1"><Image src="/brand/favicon.png" alt="" width={32} height={32} /></span>
              <div className="flex-1">
                <div className="flex items-center gap-2 font-bold">{settings.name}<span className="rounded bg-brand px-1.5 py-0.5 text-[10px] font-bold">BETA</span></div>
                <div className="text-xs text-white/75"><span className="mr-1 inline-block size-2 rounded-full bg-success align-middle" aria-hidden="true" />Online · Shopping assistant</div>
              </div>
              <button type="button" onClick={() => setCustomising(!customising)} aria-label="Customise" className="rounded-lg px-2 py-1 text-xs font-semibold hover:bg-white/10">Customise</button>
              <button type="button" onClick={newChat} aria-label="New chat" className="rounded-lg px-2 py-1 text-xs font-semibold hover:bg-white/10">New</button>
              <button type="button" onClick={() => setOpen(false)} aria-label="Collapse" className="rounded-lg p-1.5 hover:bg-white/10"><X size={20} /></button>
            </div>
            <div role="tablist" className="mt-3 flex gap-1 rounded-full bg-white/10 p-1">
              {tabs.map(([k, label]) => (
                <button key={k} role="tab" aria-selected={tab === k && !customising} onClick={() => setTab(k)} className={cn("flex-1 rounded-full py-1.5 text-xs font-semibold", tab === k && !customising ? "bg-surface text-ink" : "text-white/80")}>{label}</button>
              ))}
            </div>
          </header>
          <div className="min-h-0 flex-1">{customising ? <CustomiseView /> : tab === "chat" ? <ChatTab /> : tab === "history" ? <HistoryTab /> : <AccountTab />}</div>
        </motion.section>
      )}
      </AnimatePresence>

      {!open && !greetingDismissed && (
        <div className="relative max-w-[260px] rounded-card bg-surface p-4 shadow-float">
          <button type="button" onClick={dismissGreeting} aria-label="Dismiss" className="absolute right-2 top-2 rounded p-1 text-muted hover:bg-black/5"><X size={14} /></button>
          <p className="font-bold">Welcome back, {first}!</p>
          <p className="mt-1 text-[13px] text-muted">Show me a photo of what you&apos;re looking for, and I&apos;ll find matching products.</p>
          <button type="button" onClick={() => { setOpen(true); dismissGreeting(); }} className="mt-3 w-full rounded-control bg-brand py-2 text-sm font-semibold text-white">Start chat</button>
        </div>
      )}

      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-label={open ? "Close chat" : `Open ${settings.name}`}
        aria-expanded={open}
        className={cn("relative flex size-14 items-center justify-center rounded-full text-white shadow-float", open && "max-sm:hidden")}
        style={{ background: open ? "var(--ink)" : "transparent" }}
      >
        {open ? <X size={26} aria-hidden="true" /> : <Image src="/brand/favicon.png" alt="" width={56} height={56} className="size-14 rounded-full" />}
        {!open && <span className="absolute -right-1 -top-1 rounded-full bg-strong px-1.5 py-0.5 text-[10px] font-bold">+ AI</span>}
      </button>
    </div>
  );
}
