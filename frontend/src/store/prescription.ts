"use client";

import { create } from "zustand";

/** Prescription pages uploaded in this visit (files stay in memory only). Checkout reads it for "Prescription attached (2 pages)". */
interface PrescriptionState {
  pages: { id: string; name: string; size: number }[];
  setPages: (pages: PrescriptionState["pages"]) => void;
  clear: () => void;
}

export const usePrescription = create<PrescriptionState>((set) => ({
  pages: [],
  setPages: (pages) => set({ pages }),
  clear: () => set({ pages: [] }),
}));
