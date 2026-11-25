"use client";

import { useEffect, useState } from "react";
import styles from "./ribbon.module.css";

const BANDS = [styles.s1, styles.s2, styles.s3] as const;

/** One layer of 3 copies of the same digit, each clipped to one horizontal band. */
function Layer({ digit, kind, onLastEnd }: { digit: string; kind: "out" | "in"; onLastEnd?: () => void }) {
  return (
    <span className={`${styles.layer} ${kind === "out" ? styles.out : styles.in}`}>
      {BANDS.map((band, i) => (
        <span key={i} className={`${styles.slice} ${band}`} onAnimationEnd={i === 2 ? onLastEnd : undefined}>
          {digit}
        </span>
      ))}
    </span>
  );
}

/**
 * One digit slot with the Ribbon Slice change. At rest the slot holds ONE plain span. When the digit
 * changes, the old digit's 3 ribbons slide out in opposite directions while the new digit's ribbons slide
 * in from the other side, then the layers are removed again. `instant` swaps the digit with no animation.
 */
export function RibbonDigit({ value, instant = false }: { value: string; instant?: boolean }) {
  // `from` is the previous digit while a change is playing, null at rest. `key` restarts the CSS animation.
  const [view, setView] = useState<{ value: string; from: string | null; key: number }>({ value, from: null, key: 0 });

  if (view.value !== value) {
    // A new change always replaces layers that are still playing: never more than one outgoing and one incoming.
    setView({ value, from: instant ? null : view.value, key: view.key + 1 });
  }

  const playing = view.from !== null;
  const finish = () => setView((v) => (v.from === null ? v : { ...v, from: null }));

  // Safety net in case animationend never fires (hidden element, interrupted animation).
  useEffect(() => {
    if (!playing) return;
    const t = setTimeout(finish, 650);
    return () => clearTimeout(t);
  }, [playing, view.key]);

  return (
    <span className={styles.slot} aria-hidden="true">
      {playing ? (
        <span key={view.key}>
          <Layer digit={view.from ?? ""} kind="out" />
          <Layer digit={view.value} kind="in" onLastEnd={finish} />
        </span>
      ) : (
        <span className={styles.digit}>{view.value}</span>
      )}
    </span>
  );
}
