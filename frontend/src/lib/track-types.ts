/** The shapes /track-order draws (filled by lib/track.ts from the API). */
export interface TrackStep {
  key: string;
  title: string;
  detail?: string;
  time?: string;
  state: "done" | "current" | "todo";
}
export interface TrackResult {
  id: string;
  items: number;
  headline: string;
  eta: string;
  chip: string;
  progress: number; // 0..1 along the route
  from: string;
  to: string;
  steps: TrackStep[];
}

export const BD_PHONE_RE = /^01[3-9]\d{8}$/;
