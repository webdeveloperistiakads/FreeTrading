"use client";

import { useId, useRef } from "react";
import { useThemeChoice } from "./useThemeChoice";
import "./theme.css";

/**
 * Day and night switch v2. Dark = night sky, twinkling stars, a shooting star and a cream crescent moon on a navy knob.
 * Light = day sky, clouds and the orange Freya sun with rays on a white knob. The knob squashes and stretches on each
 * click. role="switch", aria-checked = dark. Space, Enter and Shift + D toggle it.
 */
export function ThemeSwitch({ className }: { className?: string }) {
  const { mounted, resolved, toggle } = useThemeChoice();
  const u = useId().replace(/:/g, "");
  const knob = useRef<HTMLSpanElement>(null);
  const dark = resolved === "dark";

  if (!mounted) return <span className={`ts-wrap ${className ?? ""}`}><span className="ts ts-ph" aria-hidden="true" /></span>;

  const onClick = (e: React.MouseEvent<HTMLButtonElement>) => {
    const k = knob.current;
    if (k) { k.classList.remove("ts-go"); void k.offsetWidth; k.classList.add("ts-go"); }
    toggle(e.currentTarget);
  };
  const label = dark ? "Switch to light mode" : "Switch to dark mode";

  return (
    <span className={`ts-wrap ${className ?? ""}`}>
      <button type="button" role="switch" aria-checked={dark} aria-label={label} className="ts" data-dark={dark} onClick={onClick}>
        <span className="ts-track" aria-hidden="true">
          <span className="ts-sky ts-night" />
          <span className="ts-sky ts-day" />
          <span className="ts-stars"><i /><i /><i /><i /><i /><i /></span>
          <span className="ts-shoot" />
          <span className="ts-clouds"><i /><i /></span>
        </span>
        <span className="ts-knob" aria-hidden="true">
          <span className="ts-squash" ref={knob}>
            <svg viewBox="0 0 40 40" className="ts-svg" focusable="false">
              <defs>
                <radialGradient id={`${u}n`} cx=".35" cy=".3" r=".9"><stop offset="0" stopColor="#3A4266" /><stop offset="1" stopColor="#1C2140" /></radialGradient>
                <radialGradient id={`${u}w`} cx=".35" cy=".3" r=".9"><stop offset="0" stopColor="#FFFFFF" /><stop offset="1" stopColor="#FFF3E6" /></radialGradient>
                <radialGradient id={`${u}c`} cx=".35" cy=".3" r=".9"><stop offset="0" stopColor="#FFF8EA" /><stop offset=".6" stopColor="#F1DDB6" /><stop offset="1" stopColor="#D4B886" /></radialGradient>
                <radialGradient id={`${u}o`} cx=".35" cy=".3" r=".9"><stop offset="0" stopColor="#FFD98A" /><stop offset=".55" stopColor="#FF9A3D" /><stop offset="1" stopColor="#F0610F" /></radialGradient>
                <mask id={`${u}m`}>
                  <rect width="40" height="40" fill="#fff" />
                  <circle className="ts-mask-c" cx="27" cy="13" r="10" fill="#000" />
                </mask>
              </defs>
              <circle className="ts-body-night" cx="20" cy="20" r="19" fill={`url(#${u}n)`} />
              <circle className="ts-body-day" cx="20" cy="20" r="19" fill={`url(#${u}w)`} />
              <g className="ts-moon-g">
                <circle cx="20" cy="20" r="11.5" fill={`url(#${u}c)`} mask={`url(#${u}m)`} />
                <g className="ts-craters" fill="rgba(150,120,70,.3)">
                  <circle cx="14.5" cy="22" r="1.8" /><circle cx="18.5" cy="27" r="1.2" /><circle cx="13" cy="17.5" r="1" />
                </g>
              </g>
              <g className="ts-sun-g">
                <circle cx="20" cy="20" r="8.5" fill={`url(#${u}o)`} />
                <g className="ts-rays" stroke="#FFB347" strokeWidth="2.2" strokeLinecap="round">
                  {Array.from({ length: 8 }, (_, k) => <line key={k} x1="20" y1="4.2" x2="20" y2="7" transform={`rotate(${k * 45} 20 20)`} />)}
                </g>
              </g>
            </svg>
          </span>
        </span>
      </button>
      <span className="ts-tip" role="tooltip">{label} <kbd>Shift D</kbd></span>
    </span>
  );
}
