"use client";

import { useEffect } from "react";
import "./order-success.css";

/**
 * The success animation (about 1.6s): a ring draws, an orange disc pops in, the check draws, two rings expand and 8 sparks burst.
 * Pure CSS (transform, opacity, stroke-dashoffset). A light haptic fires when the check appears, where supported.
 */
export function SuccessCheck() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const id = window.setTimeout(() => navigator.vibrate?.(30), 1350);
    return () => window.clearTimeout(id);
  }, []);
  return (
    <div className="os-anim" role="img" aria-label="Order placed">
      <svg viewBox="0 0 180 180" aria-hidden="true">
        <circle className="os-wave" cx="90" cy="90" r="56" />
        <circle className="os-wave w2" cx="90" cy="90" r="56" />
        <circle className="os-ring" cx="90" cy="90" r="70" />
        <circle className="os-ring-p" pathLength={1} cx="90" cy="90" r="70" />
        <circle className="os-disc" cx="90" cy="90" r="52" />
        <path className="os-tick" pathLength={1} d="M68 92 L84 107 L113 76" />
        <g className="os-spark">
          {[0, 45, 90, 135, 180, 225, 270, 315].map((a) => (
            <line key={a} x1="90" y1="8" x2="90" y2={a % 90 ? 14 : 18} stroke={a % 90 ? "#FFB27F" : "#F86B1B"} strokeWidth="3" strokeLinecap="round" transform={`rotate(${a} 90 90)`} />
          ))}
        </g>
      </svg>
    </div>
  );
}
