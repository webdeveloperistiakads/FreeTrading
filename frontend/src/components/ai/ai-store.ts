"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { AssistantReply } from "@/types";

export interface AiMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  image?: string; // data URL preview of an uploaded photo
  reply?: AssistantReply;
  at: string;
}

export interface Conversation {
  id: string;
  title: string;
  preview: string;
  tags?: string[];
  at: string; // ISO
  messages: AiMessage[];
}

export interface AiSettings {
  name: string;
  accent: string;
  textSize: "Small" | "Medium" | "Large";
  style: "Short" | "Detailed";
  memoryOn: boolean;
}

export const accents = [
  { label: "Orange", value: "#F86B1B" },
  { label: "Green", value: "#1F9D55" },
  { label: "Blue", value: "#2F6FB5" },
  { label: "Pink", value: "#BE185D" },
  { label: "Purple", value: "#7C3AED" },
] as const;

const day = 86400000;
const now = Date.now();
const iso = (ms: number) => new Date(ms).toISOString();

/** Seeded history (mock). */
export const seedHistory: Conversation[] = [
  { id: "h1", title: "Finding earbuds by photo", preview: "Found 3 matches. The first has noise cancelling…", tags: ["Photo · 3 products"], at: iso(now - 3600000), messages: [] },
  { id: "h2", title: "Eid gift for my mother", preview: "You added the three-piece to your cart", tags: ["3 products"], at: iso(now - day - 2 * 3600000), messages: [] },
  { id: "h3", title: "Where is order FT-261109-0042?", preview: "With the Pathao rider, arriving today", at: iso(now - day - 5 * 3600000), messages: [] },
  { id: "h4", title: "Which rice cooker is better?", preview: "Compared 2 models", tags: ["Compare"], at: iso(now - 4 * day), messages: [] },
  { id: "h5", title: "How do I return something?", preview: "Tap 'Request return' in My orders…", at: iso(now - 20 * day), messages: [] },
];

export const seedMemories = [
  { id: "m1", label: "Default address", value: "House 12, Road 7, Sector 4, Uttara" },
  { id: "m2", label: "Typical budget", value: "৳1,500 – ৳3,000" },
  { id: "m3", label: "Favourite categories", value: "Electronics, Fashion" },
  { id: "m4", label: "Panjabi size", value: "L (40)" },
];

interface AiState {
  open: boolean;
  greetingDismissed: boolean;
  tab: "chat" | "history" | "account";
  customising: boolean;
  settings: AiSettings;
  messages: AiMessage[];
  history: Conversation[];
  memories: typeof seedMemories;
  setOpen: (o: boolean) => void;
  dismissGreeting: () => void;
  setTab: (t: AiState["tab"]) => void;
  setCustomising: (c: boolean) => void;
  updateSettings: (s: Partial<AiSettings>) => void;
  addMessage: (m: AiMessage) => void;
  newChat: () => void;
  openConversation: (id: string) => void;
  deleteAll: () => void;
  removeMemory: (id: string) => void;
}

export const useAi = create<AiState>()(
  persist(
    (set, get) => ({
      open: false,
      greetingDismissed: false,
      tab: "chat",
      customising: false,
      settings: { name: "Freya AI", accent: accents[0].value, textSize: "Medium", style: "Short", memoryOn: true },
      messages: [],
      history: seedHistory,
      memories: seedMemories,
      setOpen: (open) => set({ open }),
      dismissGreeting: () => set({ greetingDismissed: true }),
      setTab: (tab) => set({ tab, customising: false }),
      setCustomising: (customising) => set({ customising }),
      updateSettings: (s) => set((st) => ({ settings: { ...st.settings, ...s } })),
      addMessage: (m) => set((st) => ({ messages: [...st.messages, m] })),
      newChat: () => {
        const { messages, history } = get();
        const first = messages.find((m) => m.role === "user");
        const saved: Conversation[] = first
          ? [{ id: `c${Date.now()}`, title: first.text.slice(0, 40) || "Photo search", preview: messages[messages.length - 1]?.text.slice(0, 60) ?? "", at: new Date().toISOString(), messages }, ...history]
          : history;
        set({ messages: [], history: saved, tab: "chat", customising: false });
      },
      openConversation: (id) => {
        const c = get().history.find((x) => x.id === id);
        set({ messages: c?.messages ?? [], tab: "chat" });
      },
      deleteAll: () => set({ history: [], messages: [] }),
      removeMemory: (id) => set((st) => ({ memories: st.memories.filter((m) => m.id !== id) })),
    }),
    { name: "ft-ai", partialize: (s) => ({ greetingDismissed: s.greetingDismissed, settings: s.settings, messages: s.messages, history: s.history, memories: s.memories }) },
  ),
);
