"use client";

import { useEffect, useRef, useState } from "react";

export interface CountdownState {
  hours: number;
  minutes: number;
  seconds: number;
  totalMs: number;
  ended: boolean;
  /** False on the server and on the very first client render (show "--"). */
  ready: boolean;
  /**
   * True when the digits must change without animation: the first update, and any update where the
   * clock moved by more than one second (for example coming back to a tab that was in the background).
   */
  instant: boolean;
}

const EMPTY: CountdownState = { hours: 0, minutes: 0, seconds: 0, totalMs: 0, ended: false, ready: false, instant: true };

function compute(endMs: number, previous: CountdownState): CountdownState {
  const totalMs = Math.max(0, endMs - Date.now());
  const total = Math.ceil(totalMs / 1000); // 59.2 s left reads as 59, the last second reads 1 then 0
  const seconds = total % 60;
  const instant = !previous.ready || Math.abs(Math.ceil(previous.totalMs / 1000) - total) !== 1;
  return {
    hours: Math.floor(total / 3600),
    minutes: Math.floor((total % 3600) / 60),
    seconds,
    totalMs,
    ended: totalMs <= 0,
    ready: true,
    instant,
  };
}

/**
 * Ticking countdown to `endsAt` (ISO string or ms timestamp).
 * Always computed from the clock (never "minus one"), so it cannot drift or freeze in a background tab.
 * Each tick is scheduled for the next second boundary, and the time is recomputed when the tab is shown again.
 */
export function useCountdown(endsAt: string | number, onEnd?: () => void): CountdownState {
  const [state, setState] = useState<CountdownState>(EMPTY);
  const onEndRef = useRef(onEnd);
  onEndRef.current = onEnd;

  useEffect(() => {
    const endMs = typeof endsAt === "number" ? endsAt : new Date(endsAt).getTime();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;
    let last = EMPTY;
    let announced = false;

    const update = () => {
      if (stopped) return;
      last = compute(endMs, last);
      setState(last);
      if (last.ended) {
        if (!announced) {
          announced = true;
          onEndRef.current?.();
        }
        return; // zero: stop ticking
      }
      timer = setTimeout(update, 1000 - (Date.now() % 1000) + 5);
    };
    const onVisible = () => {
      if (document.visibilityState !== "visible" || stopped) return;
      clearTimeout(timer);
      update();
    };

    update();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      stopped = true;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [endsAt]);

  return state;
}
