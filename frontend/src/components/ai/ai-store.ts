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

export interface Memory {
  id: string;
  label: string;
  value: string;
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

interface AiState {
  greetingDismissed: boolean;
  tab: "chat" | "history" | "account";
  customising: boolean;
  settings: AiSettings;
  messages: AiMessage[];
  history: Conversation[];
  memories: Memory[];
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
      greetingDismissed: false,
      tab: "chat",
      customising: false,
      settings: { name: "Freya AI", accent: accents[0].value, textSize: "Medium", style: "Short", memoryOn: true },
      messages: [],
      history: [],
      memories: [],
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
    // version 1 drops the made-up history and memories that version 0 started with
    { name: "ft-ai", version: 1, migrate: (old) => ({ ...(old as AiState), history: [], memories: [] }), partialize: (s) => ({ greetingDismissed: s.greetingDismissed, settings: s.settings, messages: s.messages, history: s.history, memories: s.memories }) },
  ),
);
