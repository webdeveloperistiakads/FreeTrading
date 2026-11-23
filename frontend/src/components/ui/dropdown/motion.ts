/**
 * Every dropdown timing, in one place. The CSS reads the same numbers from custom properties that applyMotionVars() writes on
 * <html>, and the gliding highlight reads them from here, so changing a value here changes the whole system.
 * Only transform, opacity, filter and clip-path are animated.
 */
export const EASE = {
  out: [0.16, 1, 0.3, 1] as const, // open, rows, highlight
  in: [0.4, 0, 1, 1] as const, // close
  spring: [0.34, 1.56, 0.64, 1] as const, // chevron
};

export const MS = {
  open: 280, // the panel grows out of its trigger
  row: 220, // each row fades in and slides down 4px
  rowDelay: 40, // rows start 40ms after open
  rowStagger: 22, // 22ms between rows
  maxStaggered: 9, // only the first 9 rows are staggered
  chevron: 320, // 180° turn with a tiny spring
  press: 120, // trigger scale .98 on pointer down
  highlight: 220, // the shared highlight glides between rows
  check: 320, // the check mark draws itself
  selectCloseDelay: 120, // the panel closes this long after a selection
  close: 150, // faster and simpler than open
  reduced: 120, // prefers-reduced-motion: opacity only
  megaIntent: 120, // mega menu opens after this hover delay
  megaLeave: 200, // and closes this long after the pointer leaves
  megaPane: 280, // right pane cross-fade
  sheetOpen: 420, // mobile bottom sheet
  sheetClose: 220,
  sheetRowStagger: 30,
  sheetRowDelay: 120,
} as const;

export const CSS_EASE = {
  out: "cubic-bezier(.16,1,.3,1)",
  in: "cubic-bezier(.4,0,1,1)",
  spring: "cubic-bezier(.34,1.56,.64,1)",
} as const;

/** Slow motion for studying the animation (the /dev/dropdowns "×4" switch). 1 = normal. */
export const motionScale = { value: 1 };

export function setMotionScale(n: number) {
  motionScale.value = n;
  if (typeof document !== "undefined") document.documentElement.style.setProperty("--dd-slow", String(n));
}

/** Writes the timings as CSS custom properties so the stylesheet uses exactly these numbers. */
export function applyMotionVars() {
  if (typeof document === "undefined") return;
  const s = document.documentElement.style;
  const set = (k: string, v: string | number) => s.setProperty(k, String(v));
  set("--dd-open", `${MS.open}ms`);
  set("--dd-row", `${MS.row}ms`);
  set("--dd-row-delay", `${MS.rowDelay}ms`);
  set("--dd-row-stagger", `${MS.rowStagger}ms`);
  set("--dd-chevron", `${MS.chevron}ms`);
  set("--dd-press", `${MS.press}ms`);
  set("--dd-check", `${MS.check}ms`);
  set("--dd-close", `${MS.close}ms`);
  set("--dd-reduced", `${MS.reduced}ms`);
  set("--dd-megapane", `${MS.megaPane}ms`);
  set("--dd-sheet-open", `${MS.sheetOpen}ms`);
  set("--dd-sheet-close", `${MS.sheetClose}ms`);
  set("--dd-sheet-stagger", `${MS.sheetRowStagger}ms`);
  set("--dd-sheet-delay", `${MS.sheetRowDelay}ms`);
  set("--dd-ease-out", CSS_EASE.out);
  set("--dd-ease-in", CSS_EASE.in);
  set("--dd-ease-spring", CSS_EASE.spring);
  if (!s.getPropertyValue("--dd-slow")) set("--dd-slow", 1);
}
