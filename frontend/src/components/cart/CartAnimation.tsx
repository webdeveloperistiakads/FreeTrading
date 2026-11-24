"use client";

import { useEffect, useRef } from "react";
import gsap from "gsap";
import { cn } from "@/lib/utils";

/**
 * The Freya shopping-cart scene: a line-drawn cart rolls in, three items drop into the basket, then it rolls away.
 *
 *  full   about 1.4s: roll in (0.42s) + wobble, items drop (0.46-1.0s), roll off (0.4s). If the data is not ready the
 *         cart keeps rolling in place (wheels spin, items bob) until `ready` turns true, then rolls off.
 *  short  about 0.6s: roll in and roll off, no item drops.
 *  exit   0.5s: the cart (already loaded) rolls off to the right. Used before the checkout page.
 *  idle   the cart sits in the middle and gently rocks (empty cart).
 *
 * Every part is its own SVG group (ground, speed lines, cart, wheels, items). GSAP tweens plain numbers in one state
 * object and render() writes them as SVG transform attributes, so the origin of every rotation is explicit.
 * Colours come from the theme tokens: ink (var(--ink)) flips to white in the Dark theme.
 */
export type CartAnimMode = "full" | "short" | "exit" | "idle";

const W = 520;
const CX = W / 2;
const ROLL_START = -340;
const ROLL_END = 340;
const WHEEL_R = 9;
const WHEELS = [
  { cx: -24, cy: 50 },
  { cx: 28, cy: 50 },
] as const;
const ITEM_X = [-22, 2, 26] as const;
const LABELS = ["Packing your cart…", "Checking delivery fees…", "Almost there…"] as const;
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));

interface Props {
  mode: CartAnimMode;
  /** false keeps the cart rolling in place after the intro (full / short) until the data arrives */
  ready?: boolean;
  /** called when the cart has rolled off (full, short, exit) */
  onDone?: () => void;
  /** show the changing text line under the scene */
  label?: boolean;
  className?: string;
}

export function CartAnimation({ mode, ready = true, onDone, label = true, className }: Props) {
  const root = useRef<SVGSVGElement>(null);
  const labelEl = useRef<HTMLParagraphElement>(null);
  const readyRef = useRef(ready);
  const kick = useRef<(() => void) | null>(null);
  const doneRef = useRef(onDone);
  doneRef.current = onDone;

  useEffect(() => {
    readyRef.current = ready;
    if (ready) kick.current?.();
  }, [ready]);

  useEffect(() => {
    const svg = root.current;
    if (!svg) return;
    const q = <T extends Element>(sel: string) => svg.querySelector(sel) as T;
    const move = q<SVGGElement>("[data-move]");
    const tilt = q<SVGGElement>("[data-tilt]");
    const lines = q<SVGGElement>("[data-lines]");
    const dashes = q<SVGLineElement>("[data-dashes]");
    const wheels = [...svg.querySelectorAll<SVGGElement>("[data-wheel]")];
    const items = [...svg.querySelectorAll<SVGGElement>("[data-item]")];
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    // Everything animated lives in this one object.
    const s = {
      x: mode === "exit" || mode === "idle" ? 0 : ROLL_START,
      roll: 0, // extra wheel travel while the cart rolls in place
      wob: 0,
      dip: 0,
      rock: 0,
      bob: 0,
      speedMin: 0, // keeps the speed streaks alive while rolling in place
      lines: 0,
      it: items.map((_, i) => ({ y: mode === "exit" ? 0 : -160, sx: 1, sy: 1, o: mode === "exit" ? 1 : 0, i })),
    };
    let lastX = s.x;
    let lastT = performance.now();
    let speed = 0; // px per second

    const render = () => {
      const now = performance.now();
      const dt = Math.max(1, now - lastT) / 1000;
      const v = (s.x - lastX) / dt;
      speed = speed * 0.5 + v * 0.5; // light smoothing
      lastX = s.x;
      lastT = now;
      const sp = clamp(Math.abs(speed) / 1800, 0, 1);
      // Tilts back (up to 4 degrees) as it speeds up. The pivot is the rear wheel.
      const tiltDeg = -4 * clamp(speed / 1800, 0, 1) + s.wob + s.rock;
      const bounce = Math.sin((s.x + s.roll) * 0.32) * 1.4 * Math.max(sp, s.speedMin) + s.dip + Math.sin(s.bob) * 0.6;
      move.setAttribute("transform", `translate(${s.x.toFixed(2)} 0)`);
      tilt.setAttribute("transform", `translate(0 ${bounce.toFixed(2)}) rotate(${tiltDeg.toFixed(2)} ${WHEELS[0].cx} ${WHEELS[0].cy + WHEEL_R})`);
      const travel = s.x + s.roll;
      const deg = (travel * 360) / (2 * Math.PI * WHEEL_R);
      wheels.forEach((w, i) => w.setAttribute("transform", `rotate(${deg.toFixed(1)} ${WHEELS[i]!.cx} ${WHEELS[i]!.cy})`));
      const streak = Math.max(sp, s.speedMin);
      dashes.setAttribute("stroke-dashoffset", String(-(travel * 0.7) % 40));
      dashes.style.opacity = String(streak * 0.9);
      lines.style.opacity = String(Math.max(s.lines, streak * 0.4));
      items.forEach((el, i) => {
        const it = s.it[i]!;
        el.style.opacity = String(it.o);
        el.setAttribute("transform", `translate(0 ${(it.y + Math.sin(s.bob + i * 1.3) * (s.speedMin > 0 ? 1.6 : 0)).toFixed(2)}) scale(${it.sx.toFixed(3)} ${it.sy.toFixed(3)})`);
      });
    };

    const setLabel = (text: string) => {
      const el = labelEl.current;
      if (!el) return;
      el.textContent = text;
      gsap.fromTo(el, { opacity: 0, y: 4 }, { opacity: 1, y: 0, duration: 0.18, overwrite: true });
    };

    const labelNode = labelEl.current;
    const timelines: gsap.core.Timeline[] = [];
    const tweens: gsap.core.Tween[] = [];
    let finished = false;
    const finish = () => {
      if (finished) return;
      finished = true;
      doneRef.current?.();
    };

    const drop = (tl: gsap.core.Timeline, i: number, t: number) => {
      const it = s.it[i]!;
      tl.set(it, { o: 1 }, t)
        .fromTo(it, { y: -160 }, { y: 0, duration: 0.15, ease: "power2.in", onUpdate: render }, t)
        // squash and stretch on landing
        .to(it, { sy: 0.68, sx: 1.2, duration: 0.05, ease: "power1.out", onUpdate: render }, t + 0.15)
        .to(it, { sy: 1.12, sx: 0.93, duration: 0.06, onUpdate: render }, t + 0.2)
        .to(it, { sy: 1, sx: 1, duration: 0.06, onUpdate: render }, t + 0.26)
        // the cart dips 2px under the weight
        .to(s, { dip: 2, duration: 0.05, onUpdate: render }, t + 0.15)
        .to(s, { dip: 0, duration: 0.12, ease: "power2.out", onUpdate: render }, t + 0.2);
    };

    const outro = (duration: number, anticipate = false) => {
      const tl = gsap.timeline({ onComplete: finish });
      timelines.push(tl);
      if (anticipate) tl.to(s, { x: -8, duration: 0.1, ease: "power1.out", onUpdate: render });
      tl.to(s, { lines: 1, duration: duration * 0.35, onUpdate: render }, anticipate ? 0.1 : 0)
        .to(s, { x: ROLL_END, duration: anticipate ? duration - 0.1 : duration, ease: "power2.in", onUpdate: render }, anticipate ? 0.1 : 0);
      return tl;
    };

    // Waiting for data after the intro: the cart keeps rolling in place, the items bob.
    let holding = false;
    const hold = () => {
      if (holding) return;
      holding = true;
      s.speedMin = 0.45;
      tweens.push(gsap.to(s, { roll: "+=1400", duration: 3, ease: "none", repeat: -1, onUpdate: render }));
      tweens.push(gsap.to(s, { bob: Math.PI * 200, duration: 200 * 0.9, ease: "none", onUpdate: render }));
    };
    let introDone = false;
    let outroStarted = false;
    const maybeOut = () => {
      if (!introDone || outroStarted) return;
      if (!readyRef.current) {
        hold();
        return;
      }
      outroStarted = true;
      tweens.forEach((t) => t.kill());
      s.speedMin = 0;
      outro(0.4);
    };
    kick.current = maybeOut;

    render();
    if (reduced) {
      // No movement for reduced motion: show the cart in place and finish straight away.
      s.x = 0;
      s.it.forEach((it) => Object.assign(it, { y: 0, o: mode === "idle" ? 0 : 1 }));
      render();
      if (mode !== "idle") queueMicrotask(finish);
      if (label && mode !== "idle") setLabel(LABELS[0]);
      return () => {
        kick.current = null;
      };
    }

    if (mode === "idle") {
      s.rock = -1.5;
      timelines.push(
        gsap
          .timeline({ repeat: -1, yoyo: true })
          .to(s, { rock: 1.5, duration: 1.2, ease: "sine.inOut", onUpdate: render }),
      );
      tweens.push(gsap.to(s, { bob: Math.PI * 100, duration: 100, ease: "none", onUpdate: render }));
    } else if (mode === "exit") {
      if (label) setLabel("Heading to checkout…");
      outro(0.5, true);
    } else {
      const short = mode === "short";
      const intro = gsap.timeline({
        onComplete: () => {
          introDone = true;
          maybeOut();
        },
      });
      timelines.push(intro);
      if (label) setLabel(LABELS[0]);
      if (short) {
        intro.to(s, { x: 0, duration: 0.3, ease: "power3.out", onUpdate: render });
      } else {
        intro.to(s, { x: 0, duration: 0.42, ease: "power3.out", onUpdate: render }, 0);
        // a little forward wobble as it stops
        intro
          .to(s, { wob: 2.6, duration: 0.07, ease: "power1.out", onUpdate: render }, 0.42)
          .to(s, { wob: -1, duration: 0.08, onUpdate: render }, 0.49)
          .to(s, { wob: 0, duration: 0.1, ease: "power2.out", onUpdate: render }, 0.57);
        [0.46, 0.58, 0.7].forEach((t, i) => drop(intro, i, t));
        intro.call(() => label && setLabel(LABELS[1]), undefined, 0.45);
        intro.call(() => label && setLabel(LABELS[2]), undefined, 0.85);
        intro.to({}, { duration: 0 }, 1.0); // the intro is exactly 1.0s long
      }
    }

    return () => {
      kick.current = null;
      timelines.forEach((t) => t.kill());
      tweens.forEach((t) => t.kill());
      if (labelNode) gsap.killTweensOf(labelNode);
    };
  }, [mode, label]);

  return (
    <div className={cn("cart-scene flex flex-col items-center", className)} data-cart-scene={mode}>
      <svg ref={root} viewBox={`0 0 ${W} 160`} className="h-[10rem] w-[min(32.5rem,100%)]" role="img" aria-label="Shopping cart animation" fill="none" strokeLinecap="round" strokeLinejoin="round">
        {/* ground and speed streaks */}
        <g data-ground>
          <line x1="0" y1="139" x2={W} y2="139" className="cart-ground" strokeWidth="2" />
          <line data-dashes x1="0" y1="147" x2={W} y2="147" className="cart-ground" strokeWidth="2.5" strokeDasharray="14 26" style={{ opacity: 0 }} />
        </g>
        <g transform={`translate(${CX} 80)`}>
          <g data-move>
            {/* motion lines behind the cart, only visible while it speeds off */}
            <g data-lines style={{ opacity: 0 }} className="cart-ground" strokeWidth="2.5">
              <line x1="-120" y1="-30" x2="-92" y2="-30" />
              <line x1="-132" y1="-8" x2="-90" y2="-8" />
              <line x1="-118" y1="14" x2="-88" y2="14" />
              <line x1="-126" y1="36" x2="-94" y2="36" />
            </g>
            <g data-tilt>
              {/* basket: soft fill at the back */}
              <path data-cart-basket d="M-48 -24 H52 L40 22 H-36 Z" fill="#FEF5EE" stroke="none" />
              {/* items sit between the basket back and its slats */}
              {ITEM_X.map((x, i) => (
                <g key={i} transform={`translate(${x} 18)`}>
                  <g data-item={i} style={{ opacity: 0 }}>
                    {i === 0 && (
                      <>
                        <rect x="-10" y="-24" width="20" height="24" rx="3" fill="#F86B1B" className="cart-line" strokeWidth="2" />
                        <text x="0" y="-8" textAnchor="middle" fontSize="9" fontWeight="800" fill="#fff" stroke="none" fontFamily="inherit">FT</text>
                      </>
                    )}
                    {i === 1 && (
                      <>
                        <path d="M-5 -20 Q-5 -29 0 -29 Q5 -29 5 -20" className="cart-line" strokeWidth="2" />
                        <rect x="-10" y="-20" width="20" height="20" rx="2" fill="#15181D" className="cart-line" strokeWidth="2" />
                      </>
                    )}
                    {i === 2 && (
                      <>
                        <rect x="-10" y="-18" width="20" height="18" rx="2" fill="#FFD9BF" className="cart-line" strokeWidth="2" />
                        <rect x="-2" y="-18" width="4" height="18" fill="#F86B1B" stroke="none" />
                        <path d="M0 -18 Q-8 -28 -10 -21 Q-8 -16 0 -18 M0 -18 Q8 -28 10 -21 Q8 -16 0 -18" stroke="#F86B1B" strokeWidth="2" />
                      </>
                    )}
                  </g>
                </g>
              ))}
              {/* cart body and handle */}
              <g className="cart-line" strokeWidth="2.5">
                <path d="M-48 -24 H52 L40 22 H-36 Z" />
                <path d="M-44 -8 H48 M-40 8 H44" strokeWidth="1.8" opacity="0.45" />
                <path d="M-48 -24 H-60 L-68 -44 H-82" />
                <path d="M-30 22 L-24 41 M34 22 L28 41" />
              </g>
              {/* wheels: ring and spokes rotate, hub is orange */}
              {WHEELS.map((w, i) => (
                <g key={i}>
                  <circle cx={w.cx} cy={w.cy} r={WHEEL_R} fill="var(--surface, #fff)" className="cart-line" strokeWidth="2.5" />
                  <g data-wheel={i}>
                    <path d={`M${w.cx - 6} ${w.cy} H${w.cx + 6} M${w.cx} ${w.cy - 6} V${w.cy + 6}`} className="cart-line" strokeWidth="1.6" />
                    <circle cx={w.cx} cy={w.cy} r="3.2" fill="#F86B1B" stroke="none" />
                  </g>
                </g>
              ))}
            </g>
          </g>
        </g>
      </svg>
      {label && (
        <p ref={labelEl} className="mt-2 h-5 text-sm font-semibold text-muted" aria-live="polite">
          {mode === "full" || mode === "short" ? LABELS[0] : ""}
        </p>
      )}
    </div>
  );
}
