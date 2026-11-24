type VT = { ready: Promise<void>; finished: Promise<void>; updateCallbackDone: Promise<void>; skipTransition: () => void };
type VTDoc = Document & { startViewTransition?: (cb: () => void) => VT };

let running = false;

/**
 * The only place that calls document.startViewTransition (used by the theme switch). The browser aborts a transition whose update
 * callback takes more than about 4 s, and throws "Transition was aborted because of timeout in DOM update". So:
 *  - `update` must change the DOM synchronously (wrap React state in flushSync); never await anything in it;
 *  - no transition runs when unsupported, with reduced motion, in a background tab, or while another one is running (update just runs);
 *  - every promise is caught, and a 2.5 s safety timer skips a transition that is still running.
 * Returns the transition (so the caller can animate pseudo-elements on `ready`), or null when update ran without one.
 */
export function safeViewTransition(update: () => void, opts: { onDone?: () => void } = {}): VT | null {
  const doc = document as VTDoc;
  if (
    typeof doc.startViewTransition !== "function" ||
    matchMedia("(prefers-reduced-motion: reduce)").matches ||
    document.visibilityState !== "visible" ||
    running
  ) {
    update();
    opts.onDone?.();
    return null;
  }
  running = true;
  let t: VT;
  try {
    t = doc.startViewTransition(update);
  } catch {
    running = false;
    update();
    opts.onDone?.();
    return null;
  }
  const timer = window.setTimeout(() => {
    try { t.skipTransition(); } catch {}
    running = false;
  }, 2500);
  t.ready.catch(() => {});
  t.updateCallbackDone.catch(() => {});
  t.finished.catch(() => {}).finally(() => {
    window.clearTimeout(timer);
    running = false;
    opts.onDone?.();
  });
  return t;
}
