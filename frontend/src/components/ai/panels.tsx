"use client";

import { ViewAllButton } from "@/components/ui/ViewAllButton";
import { useMemo, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { useAuth } from "@/lib/auth/AuthProvider";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { TakaText } from "@/components/ui/money";
import { ChatCircleDots, MagnifyingGlass, Trash, X } from "@/components/ui/icons";
import { accents, useAi, type Conversation } from "@/components/ai/ai-store";
import { cn } from "@/lib/utils";
import { LiquidButton } from "@/components/ui/LiquidButton";

function group(c: Conversation): string {
  const age = (Date.now() - new Date(c.at).getTime()) / 86400000;
  return age < 1 ? "Today" : age < 2 ? "Yesterday" : age < 7 ? "This week" : "Earlier";
}
const when = (c: Conversation) => {
  const d = new Date(c.at);
  const g = group(c);
  return g === "Today" || g === "Yesterday"
    ? new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", hour: "2-digit", minute: "2-digit", hour12: false }).format(d)
    : new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Dhaka", day: "numeric", month: "short" }).format(d);
};

export function HistoryTab() {
  const { history, newChat, openConversation, deleteAll, settings } = useAi();
  const [q, setQ] = useState("");
  const [confirm, setConfirm] = useState(false);
  const groups = useMemo(() => {
    const filtered = history.filter((c) => !q || c.title.toLowerCase().includes(q.toLowerCase()) || c.preview.toLowerCase().includes(q.toLowerCase()));
    return ["Today", "Yesterday", "This week", "Earlier"].map((g) => [g, filtered.filter((c) => group(c) === g)] as const).filter(([, l]) => l.length);
  }, [history, q]);
  return (
    <div className="flex h-full flex-col">
      <div className="space-y-3 border-b border-line p-4">
        <label className="flex items-center gap-2 rounded-full border border-line px-3 py-2 text-sm">
          <MagnifyingGlass size="1.125rem" aria-hidden="true" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search old chats" aria-label="Search old chats" className="min-w-0 flex-1 bg-transparent outline-none" />
        </label>
        <LiquidButton type="button" variant="primary" size="none" onClick={newChat} className="w-full py-2.5 text-sm" style={{ background: settings.accent }}>+ Start a new chat</LiquidButton>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {groups.length === 0 && <p className="text-sm text-muted">No chats yet.</p>}
        {groups.map(([g, list]) => (
          <section key={g} aria-label={g}>
            <h3 className="eyebrow mb-2 text-muted">{g}</h3>
            <ul className="space-y-2">
              {list.map((c) => (
                <li key={c.id}>
                  <LiquidButton type="button" variant="soft" size="none" onClick={() => openConversation(c.id)} className="w-full justify-start gap-3 rounded-card p-3 text-left font-normal">
                    <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-brand-soft text-brand"><ChatCircleDots size="1.25rem" weight="duotone" aria-hidden="true" /></span>
                    <span className="min-w-0 flex-1">
                      <span className="flex justify-between gap-2"><span className="line-clamp-1 text-sm font-semibold">{c.title}</span><span className="shrink-0 text-xs text-muted">{when(c)}</span></span>
                      <span className="line-clamp-1 text-xs text-muted">{c.preview}</span>
                      {c.tags && <span className="mt-1 flex gap-1">{c.tags.map((t) => <span key={t} className="rounded-full bg-page px-2 py-0.5 text-[0.625rem] font-medium text-muted">{t}</span>)}</span>}
                    </span>
                  </LiquidButton>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
      <div className="flex items-center justify-between border-t border-line px-4 py-3 text-xs text-muted">
        <span>Chats are saved for 90 days</span>
        <LiquidButton type="button" variant="soft" bare size="none" onClick={() => setConfirm(true)} className="h-8 gap-1 px-2 [--text:var(--danger)]"><Trash size="1rem" aria-hidden="true" /> Delete all</LiquidButton>
      </div>
      <Modal open={confirm} onOpenChange={setConfirm} title="Delete all chats?">
        <p className="text-sm text-muted">This removes every saved chat on this device. It cannot be undone.</p>
        <div className="mt-5 flex justify-end gap-3">
          <Button variant="outline" onClick={() => setConfirm(false)}>Keep chats</Button>
          <Button variant="dark" onClick={() => { deleteAll(); setConfirm(false); }}>Delete all</Button>
        </div>
      </Modal>
    </div>
  );
}

export function AccountTab() {
  const { memories, removeMemory, settings, updateSettings } = useAi();
  const { user } = useAuth();
  const initials = (user?.name ?? "").split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();
  return (
    <div className="h-full space-y-5 overflow-y-auto p-4">
      <div className="flex items-center gap-3 rounded-card border border-line p-3">
        <span className="flex size-12 items-center justify-center rounded-full bg-strong font-display font-extrabold text-white">{initials || "?"}</span>
        <div className="flex-1">
          <div className="font-semibold">{user?.name ?? "Guest"}</div>
          <div className="text-xs text-muted">{user?.phone ? `${user.phone.slice(0, 3)}••••••${user.phone.slice(-2)}` : "Log in to see your account"}</div>
        </div>
        <LiquidButton asChild variant="soft" size="none" className="px-3 py-1.5 text-xs"><Link href={user ? "/account/profile" : "/login"}>{user ? "Profile" : "Log in"}</Link></LiquidButton>
      </div>
      <section>
        <div className="flex items-center justify-between">
          <div><h3>What the AI remembers</h3><p className="text-xs text-muted">Used to give you better suggestions</p></div>
          <button type="button" role="switch" aria-checked={settings.memoryOn} aria-label="Use memory" onClick={() => updateSettings({ memoryOn: !settings.memoryOn })} className={cn("relative h-6 w-11 rounded-full transition-colors", settings.memoryOn ? "bg-brand" : "bg-black/20")}>
            <span className={cn("absolute top-0.5 size-5 rounded-full bg-white transition-all", settings.memoryOn ? "left-[1.375rem]" : "left-0.5")} />
          </button>
        </div>
        <ul className={cn("mt-3 space-y-2", !settings.memoryOn && "opacity-50")}>
          {memories.map((m) => (
            <li key={m.id} className="flex items-center justify-between gap-2 rounded-lg bg-page px-3 py-2 text-sm">
              <span><span className="block text-xs text-muted">{m.label}</span><TakaText>{m.value}</TakaText></span>
              <LiquidButton type="button" variant="icon" bare size="none" onClick={() => removeMemory(m.id)} aria-label={`Forget ${m.label}`} className="size-7 [--text:var(--muted)]"><X size="1rem" /></LiquidButton>
            </li>
          ))}
        </ul>
      </section>
      <section>
        <div className="flex items-center justify-between"><h3>Recent orders</h3><ViewAllButton href="/account/orders" label="See all" size="sm" /></div>
        <p className="mt-2 text-sm text-muted">Your orders and their progress are on the My orders page.</p>
      </section>
    </div>
  );
}

export function CustomiseView() {
  const { settings, updateSettings, setCustomising } = useAi();
  return (
    <div className="h-full space-y-5 overflow-y-auto p-4">
      <div className="flex items-start justify-between">
        <div><h3 className="text-[1.0625rem]">Make it yours</h3><p className="text-xs text-muted">Changes show instantly</p></div>
        <LiquidButton type="button" variant="soft" bare size="none" onClick={() => setCustomising(false)} className="h-8 px-3 text-sm [--text:var(--brand)]">Done</LiquidButton>
      </div>
      <label className="block text-sm font-medium">Assistant name
        <input value={settings.name} maxLength={20} onChange={(e) => updateSettings({ name: e.target.value })} className="mt-1 w-full rounded-control border border-line px-3 py-2.5 text-sm" />
        <span className="text-xs font-normal text-muted">e.g. &apos;My shopping buddy&apos;. Up to 20 characters.</span>
      </label>
      <fieldset>
        <legend className="mb-2 text-sm font-medium">Chat colour</legend>
        <div className="flex gap-2">
          {accents.map((a) => (
            <button key={a.value} type="button" aria-label={a.label} aria-pressed={settings.accent === a.value} onClick={() => updateSettings({ accent: a.value })} className={cn("size-9 rounded-full border-2", settings.accent === a.value ? "border-ink" : "border-transparent")} style={{ background: a.value }} />
          ))}
        </div>
      </fieldset>
      {([["Text size", "textSize", ["Small", "Medium", "Large"]], ["Answer style", "style", ["Short", "Detailed"]]] as const).map(([label, key, options]) => (
        <fieldset key={key}>
          <legend className="mb-2 text-sm font-medium">{label}</legend>
          <div role="radiogroup" className="flex gap-2">
            {options.map((o) => (
              <LiquidButton key={o} type="button" variant={settings[key] === o ? "dark" : "soft"} size="none" role="radio" aria-checked={settings[key] === o} onClick={() => updateSettings({ [key]: o } as never)} className="rounded-full px-4 py-1.5 text-sm">{o}</LiquidButton>
            ))}
          </div>
        </fieldset>
      ))}
      <div>
        <p className="mb-2 text-sm font-medium">Preview</p>
        <div className="rounded-2xl bg-page p-3 text-sm">
          <p>I found 3 earbuds in your budget. The first one has noise cancelling.</p>
          <div className="mt-2 flex gap-2">
            <span className="rounded-full border border-line bg-surface px-3 py-1 text-xs font-semibold">Show comparison</span>
            <span className="rounded-md px-2.5 py-1 text-xs font-semibold text-white" style={{ background: settings.accent }}>Add to cart</span>
          </div>
        </div>
      </div>
    </div>
  );
}
