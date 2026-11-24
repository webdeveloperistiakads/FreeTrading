"use client";

/**
 * The spreading reveal: the new theme spreads over the page in a soft circle that starts at (x, y).
 *
 * Why this cannot time out any more: the callback given to startViewTransition is SYNCHRONOUS. It only sets the
 * data-theme attribute and color-scheme and asks next-themes to remember the choice (no await, no waiting for React to
 * render). It finishes in a few milliseconds. A 1.5 s safety timer skips the transition if anything goes wrong, and every
 * promise of the transition is caught, so nothing is ever thrown as an unhandled error.
 *
 * View transitions are used ONLY here. Page navigation stays on the CSS fade.
 */
export type ThemeChoice = "light" | "dark" | "system";

let running = false;

const systemTheme = (): "light" | "dark" => (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");

export function revealTheme(next: ThemeChoice, x: number, y: number, setTheme: (t: string) => void) {
  const root = document.documentElement;
  const resolved = next === "system" ? systemTheme() : next;
  const apply = () => {
    root.dataset.theme = resolved;
    root.style.colorScheme = resolved;
    setTheme(next);
  };

  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const vt = (document as Document & { startViewTransition?: (cb: () => void) => ViewTransition }).startViewTransition;

  // Fallback: no View Transitions, a reveal already running, or reduced motion. Colour fade only (none with reduced motion).
  if (!vt || reduced || running) {
    if (!reduced) {
      root.classList.add("theme-anim");
      window.setTimeout(() => root.classList.remove("theme-anim"), 400);
    }
    apply();
    return;
  }

  running = true;
  root.setAttribute("data-reveal", "");
  const R = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  const D = 2 * R * 1.18;
  const size = `${D}px ${D}px`;
  const from = `${x}px ${y}px`;
  const to = `${x - D / 2}px ${y - D / 2}px`;

  let t: ViewTransition;
  try {
    t = vt.call(document, apply);
  } catch {
    running = false;
    root.removeAttribute("data-reveal");
    apply();
    return;
  }
  const timer = window.setTimeout(() => { try { t.skipTransition(); } catch { /* already done */ } }, 1500);
  const done = () => {
    window.clearTimeout(timer);
    running = false;
    root.removeAttribute("data-reveal");
  };
  t.ready
    .then(() => {
      root.animate(
        { maskSize: ["0px 0px", size], maskPosition: [from, to], webkitMaskSize: ["0px 0px", size], webkitMaskPosition: [from, to] } as unknown as PropertyIndexedKeyframes,
        { duration: 750, easing: "cubic-bezier(.65,0,.35,1)", fill: "both", pseudoElement: "::view-transition-new(root)" },
      );
    })
    .catch(() => undefined);
  t.updateCallbackDone.catch(() => undefined);
  t.finished.catch(() => undefined).finally(done);
}
