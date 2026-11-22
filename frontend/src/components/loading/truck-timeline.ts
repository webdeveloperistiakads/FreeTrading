import gsap from "gsap";
import { MorphSVGPlugin } from "gsap/MorphSVGPlugin";
import { BOX_FINAL, CAB_FINAL, TYRE } from "@/components/loading/truck-paths";

/**
 * The truck splash timeline (lazy-loaded, so the home page JavaScript does not grow).
 *
 *   0.0-0.4s  logo appears (CSS, runs before this file loads)
 *   0.4-1.2s  wordmark squeezes into the cargo box (path morph), the FT circle becomes the rear wheel and splits off the
 *             front wheel (path morph), the cab grows out of the box, headlight and mirror, the road draws itself
 *   1.2-1.45s engine start: suspension dip, exhaust puff, wheels start turning
 *   1.45-2.2s drive away: the truck accelerates to the right, the overlay is wiped away behind its back edge
 *
 * Only transform, opacity, clip-path and SVG attributes are animated.
 */
gsap.registerPlugin(MorphSVGPlugin);

export type SplashMode = "full" | "short" | "reduced";
export interface SplashRun {
  skip: () => void;
  markReady: () => void;
  destroy: () => void;
}

const TYRE_DARK = "#15181D";
const SCALE_BACK_EDGE = 96; // x of the truck's rear edge (the cargo box), in viewBox units
const HOLD_LIMIT_MS = 1500; // when the page is slow the truck idles, but never longer than this (so the splash stays under 2.5s)

export function runTruck(root: HTMLElement, mode: SplashMode, opts: { t0: number; ready: () => boolean; onDone: () => void }): SplashRun {
  const q = <T extends Element>(sel: string) => root.querySelector(sel) as T;
  const qa = <T extends Element>(sel: string) => [...root.querySelectorAll(sel)] as T[];
  const svg = q<SVGSVGElement>("svg");
  const drive = q<SVGGElement>('[data-t="drive"]');
  const body = q<SVGGElement>('[data-t="body"]');
  const glow = q<SVGElement>('[data-t="logo-glow"]');
  const cargo = q<SVGPathElement>('[data-t="cargo"]');
  const edge = q<SVGPathElement>('[data-t="cargo-edge"]');
  const cab = q<SVGPathElement>('[data-t="cab"]');
  const win = q<SVGElement>('[data-t="window"]');
  const mirror = q<SVGElement>('[data-t="mirror"]');
  const beam = q<SVGElement>('[data-t="beam"]');
  const light = q<SVGElement>('[data-t="headlight"]');
  const fre = q<SVGTextElement>('[data-t="w-freya"]');
  const tra = q<SVGTextElement>('[data-t="w-trading"]');
  const rear = q<SVGGElement>('[data-t="wheel-rear"]');
  const front = q<SVGGElement>('[data-t="wheel-front"]');
  const roads = qa<SVGElement>('[data-t="road-left"], [data-t="road-right"]');
  const speed = q<SVGElement>('[data-t="speed"]');
  const exhaust = q<SVGElement>('[data-t="exhaust"]');
  const puffs = qa<SVGElement>('[data-t="puff"]');
  const spins = qa<SVGGElement>('[data-t="spin"]');
  const wheelParts = (w: SVGGElement) => ({
    tyre: w.querySelector('[data-t="tyre"]') as SVGPathElement,
    bigft: w.querySelector('[data-t="bigft"]') as SVGElement,
    hub: w.querySelector('[data-t="hub"]') as SVGElement,
    smallft: w.querySelector('[data-t="smallft"]') as SVGElement,
  });

  // State driven by tickers: wheel spin and the drive offset.
  const st = { spinRate: 0, spinDeg: 0, x: 0 };
  const tick = () => {
    const dt = gsap.ticker.deltaRatio(60) / 60;
    st.spinDeg += st.spinRate * dt;
    spins.forEach((s) => gsap.set(s, { rotation: st.spinDeg }));
  };
  gsap.set(spins, { transformOrigin: "50% 50%" });
  // GSAP normally slows down after a long frame (the page is hydrating while the splash plays). Wall-clock time matters
  // here: the splash must never outlast its limit, so frame-lag smoothing is off while it runs.
  gsap.ticker.lagSmoothing(0);
  gsap.ticker.add(tick);

  let finished = false;
  let formed = false;
  let driving: gsap.core.Tween | null = null;
  let holdTimer: ReturnType<typeof setTimeout> | undefined;
  let idle: gsap.core.Tween[] = [];

  const finish = () => {
    if (finished) return;
    finished = true;
    gsap.ticker.remove(tick);
    gsap.ticker.lagSmoothing(500, 33);
    clearTimeout(holdTimer);
    idle.forEach((t) => t.kill());
    opts.onDone();
  };

  /* ------------------------------------------------------------------ the morph timeline (0.4s to 1.45s) */
  const tl = gsap.timeline({ paused: true, defaults: { overwrite: "auto" } });

  // initial state of the truck parts (the logo is the resting pose in the HTML)
  // the CSS keyframes of the logo phase hold their end state; hand control to GSAP from here on
  glow.style.animation = "none";
  body.style.animation = "none";
  gsap.set([cab, win, mirror, beam, light, cargo, edge, speed, exhaust], { opacity: 0 });
  gsap.set(roads, { strokeDashoffset: 1 });
  gsap.set([rear, front], { transformOrigin: "50% 50%" });
  gsap.set(front, { opacity: 0, scale: 34 / 22 });
  gsap.set([fre, tra], { letterSpacing: 0 });

  // 0.40-0.65  the wordmark squeezes together while the pill appears under it
  tl.to(glow, { opacity: 0, duration: 0.5, ease: "power1.in" }, 0.4);
  tl.to(cargo, { opacity: 1, duration: 0.15, ease: "none" }, 0.4);
  tl.to([fre, tra], { fontSize: 32, letterSpacing: -4, duration: 0.22, ease: "power2.inOut" }, 0.4);
  tl.to(fre, { x: -22, fill: "#ffffff", duration: 0.22, ease: "power2.inOut" }, 0.4);
  tl.to(tra, { x: -26, fill: "#ffffff", duration: 0.22, ease: "power2.inOut" }, 0.4);
  // 0.55-1.00  the pill morphs into the cargo box; the words settle small and clean on its side
  tl.to(cargo, { morphSVG: { shape: BOX_FINAL, shapeIndex: "auto" }, duration: 0.45, ease: "power3.inOut" }, 0.55);
  tl.to(fre, { x: -75, y: -11, fontSize: 22, letterSpacing: 0, duration: 0.4, ease: "power3.inOut" }, 0.6);
  tl.to(tra, { x: -76, y: -11, fontSize: 22, letterSpacing: 0, duration: 0.4, ease: "power3.inOut" }, 0.6);
  tl.to(edge, { opacity: 1, duration: 0.15 }, 0.95);

  // 0.40-1.10  the FT circle rolls to the front-left, becomes the rear wheel and drops into place with a bounce
  const R = wheelParts(rear);
  tl.to(rear, { x: 150, rotation: -360, duration: 0.4, ease: "power1.inOut" }, 0.4);
  tl.to(rear, { y: 172, duration: 0.4, ease: "bounce.out" }, 0.7);
  tl.to(R.tyre, { morphSVG: { shape: TYRE }, fill: TYRE_DARK, stroke: "rgba(255,255,255,0.28)", duration: 0.3, ease: "power2.inOut" }, 0.6);
  tl.to(R.bigft, { opacity: 0, duration: 0.15 }, 0.55);
  tl.to([R.hub, R.smallft], { opacity: 1, duration: 0.2 }, 0.8);

  // 0.70-1.15  a second circle splits off and rolls to the front, shrinking into the front wheel
  const F = wheelParts(front);
  tl.set(front, { opacity: 1 }, 0.7);
  tl.to(front, { x: 360, rotation: 720, duration: 0.45, ease: "power1.inOut" }, 0.7);
  tl.to(front, { y: 172, duration: 0.4, ease: "bounce.out" }, 0.78);
  tl.to(front, { scale: 1, duration: 0.3, ease: "power2.inOut" }, 0.78);
  tl.to(F.tyre, { fill: TYRE_DARK, stroke: "rgba(255,255,255,0.28)", duration: 0.3 }, 0.78);
  tl.to(F.bigft, { opacity: 0, duration: 0.15 }, 0.78);
  tl.to([F.hub, F.smallft], { opacity: 1, duration: 0.2 }, 0.95);

  // 0.80-1.20  the cab grows out of the front of the box, then window, mirror and headlight
  tl.set(cab, { opacity: 1 }, 0.8);
  tl.to(cab, { morphSVG: { shape: CAB_FINAL }, duration: 0.3, ease: "power2.out" }, 0.8);
  tl.fromTo(win, { opacity: 0, scaleX: 0, svgOrigin: "338 113" }, { opacity: 1, scaleX: 1, duration: 0.2, ease: "power2.out" }, 1.0);
  tl.to(mirror, { opacity: 1, duration: 0.12 }, 1.05);
  tl.to(light, { opacity: 1, duration: 0.08 }, 1.1);
  tl.fromTo(beam, { opacity: 0, scale: 0.2, svgOrigin: "398 150" }, { opacity: 1, scale: 1, duration: 0.2, ease: "back.out(2)" }, 1.1);

  // 0.80-1.20  the road draws itself from the centre outwards
  tl.to(roads, { strokeDashoffset: 0, duration: 0.4, ease: "power2.out" }, 0.8);

  // 1.20-1.45  engine start: the truck dips 2px, a puff of exhaust, the wheels begin to turn
  tl.to(body, { y: 2, duration: 0.1, ease: "power1.out" }, 1.2);
  tl.to(body, { y: 0, duration: 0.15, ease: "elastic.out(1, 0.5)" }, 1.3);
  tl.to(exhaust, { opacity: 1, duration: 0.05 }, 1.2);
  tl.to(st, { spinRate: 260, duration: 0.25, ease: "power1.in" }, 1.2);
  tl.fromTo(puffs, { x: 0, y: 0, scale: 0.4, opacity: 0.5 }, { x: -22, y: -16, scale: 1.7, opacity: 0, duration: 0.2, ease: "power1.out", stagger: 0.02 }, 1.2); // ends with the engine start (1.45s), so the timeline is exactly 1.45s long
  tl.call(() => {
    formed = true;
  }, undefined, 1.45);

  /* ------------------------------------------------------------------ drive away + wipe */
  const rect = () => svg.getBoundingClientRect();
  const startDrive = (duration: number) => {
    if (finished || driving) return;
    clearTimeout(holdTimer);
    idle.forEach((t) => t.kill());
    idle = [];
    const r = rect();
    const scale = r.width / 480;
    const distance = (window.innerWidth - r.left) / scale - SCALE_BACK_EDGE + 30; // rear edge leaves the screen
    root.setAttribute("data-truck-wipe", "");
    document.documentElement.setAttribute("data-truck-reveal", ""); // the page content fades up now
    gsap.to(speed, { opacity: 1, duration: duration * 0.35, ease: "power1.out" });
    gsap.to(st, { spinRate: 1500, duration, ease: "power2.in" });
    gsap.to(exhaust, { opacity: 1, duration: 0.05 });
    driving = gsap.to(st, {
      x: distance,
      duration,
      ease: "power2.in",
      onUpdate: () => {
        gsap.set(drive, { x: st.x });
        const p = driving ? driving.progress() : 1;
        const back = r.left + (SCALE_BACK_EDGE + st.x) * scale; // the truck's rear edge, in screen pixels
        const follow = Math.min(1, p * 2.6); // the wipe starts at the left screen edge and soon follows the truck
        root.style.clipPath = `inset(0 0 0 ${Math.max(0, back * follow).toFixed(1)}px)`;
      },
      onComplete: finish,
    });
  };

  /** After the engine start: drive off when the page is ready, or idle (wheels turning, exhaust puffing) until it is. */
  const afterStart = () => {
    if (finished) return;
    if (opts.ready() || performance.now() - opts.t0 >= HOLD_LIMIT_MS) {
      startDrive(0.75);
      return;
    }
    st.spinRate = 120;
    idle = [gsap.fromTo(puffs, { x: 0, y: 0, scale: 0.4, opacity: 0.5 }, { x: -22, y: -16, scale: 1.7, opacity: 0, duration: 0.6, ease: "power1.out", stagger: 0.12, repeat: -1 })];
    const poll = () => {
      if (finished || driving) return;
      if (opts.ready() || performance.now() - opts.t0 >= HOLD_LIMIT_MS) startDrive(0.75);
      else holdTimer = setTimeout(poll, 40);
    };
    holdTimer = setTimeout(poll, 40);
  };

  const poseFormed = () => {
    tl.progress(1, true);
    st.spinRate = 120;
    formed = true;
  };

  /* ------------------------------------------------------------------ run */
  if (mode === "short") {
    // the truck is already formed: it only dips, then drives off and wipes (0.8s in total)
    poseFormed();
    root.setAttribute("data-ready", "");
    gsap.to(body, { y: 2, duration: 0.08, ease: "power1.out", yoyo: true, repeat: 1, onComplete: () => startDrive(0.7) });
    gsap.to(st, { spinRate: 400, duration: 0.15 });
  } else {
    root.setAttribute("data-ready", "");
    const elapsed = performance.now() - opts.t0;
    // The logo phase is plain CSS (0 to 0.4s); the timeline starts after it. If this file arrives late, compress the
    // morph so the splash still ends before the limit.
    const wait = Math.max(0, 400 - elapsed);
    const remaining = HOLD_LIMIT_MS - Math.max(elapsed, 400);
    const need = 1.05;
    const ts = remaining / 1000 < need ? Math.min(6, need / Math.max(0.15, remaining / 1000)) : 1;
    tl.timeScale(ts);
    tl.eventCallback("onComplete", afterStart);
    tl.time(0.4);
    setTimeout(() => {
      if (!finished) tl.play();
    }, wait);
  }

  return {
    /** Click, scroll or a key: the truck instantly drives off (0.3s). */
    skip() {
      if (finished) return;
      if (driving) {
        driving.timeScale(Math.max(driving.timeScale(), 2.6));
        return;
      }
      if (!formed) poseFormed();
      tl.kill();
      startDrive(0.3);
    },
    markReady() {
      // the page finished loading while the truck was idling
      if (formed && !driving && !finished) startDrive(0.75);
    },
    destroy() {
      if (!finished) {
        finished = true;
        gsap.ticker.remove(tick);
        gsap.ticker.lagSmoothing(500, 33);
        clearTimeout(holdTimer);
      }
      tl.kill();
      driving?.kill();
      idle.forEach((t) => t.kill());
    },
  };
}
