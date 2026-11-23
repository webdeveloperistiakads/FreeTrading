"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Children, createContext, useCallback, useContext, useEffect, useId, useRef, useState } from "react";
import { applyMotionVars, EASE, MS, motionScale } from "@/components/ui/dropdown/motion";
import { cn } from "@/lib/utils";
import "./dropdown.css";

if (typeof document !== "undefined") applyMotionVars();

/* ------------------------------------------------------------------ row index (stagger) */

const RowIndex = createContext(0);

/** Style that staggers a row: the first 9 rows 22ms apart, the rest appear with the 9th. */
export const rowStyle = (i: number) => ({ "--i": Math.min(i, MS.maxStaggered - 1) }) as React.CSSProperties;
export const useRowIndex = () => useContext(RowIndex);

/* ------------------------------------------------------------------ the shared, gliding highlight */

interface HlState {
  layoutId: string;
  /** The row the highlight is on: hovered or keyboard-focused, else the selected one. */
  shown: string | null;
  setActive: (id: string | null) => void;
  selected: string | null;
}
const HlCtx = createContext<HlState | null>(null);

interface ProviderProps {
  children: React.ReactNode;
  selected?: string | null;
  active?: string | null;
  onActiveChange?: (id: string | null) => void;
  /** Index of the first row, so rows after a header keep counting. */
  start?: number;
}

/** The highlight + row-index logic with no DOM of its own (cmdk needs its rows to stay direct children of its group). */
export function DropdownHighlightProvider({ children, selected = null, active, onActiveChange, start = 0 }: ProviderProps) {
  const layoutId = useId();
  const [inner, setInner] = useState<string | null>(null);
  const current = active !== undefined ? active : inner;
  const setActive = useCallback((id: string | null) => (onActiveChange ? onActiveChange(id) : setInner(id)), [onActiveChange]);
  const items = Children.toArray(children);
  return (
    <HlCtx.Provider value={{ layoutId, shown: current ?? selected, setActive, selected }}>
      {items.map((c, i) => (
        <RowIndex.Provider key={(c as { key?: string }).key ?? i} value={start + i}>
          {c}
        </RowIndex.Provider>
      ))}
    </HlCtx.Provider>
  );
}

/** Resets the highlight to the selected row. Use as the pointer-leave handler of the list element. */
export function useHighlightReset() {
  const ctx = useContext(HlCtx);
  return () => ctx?.setActive(ctx.selected);
}

/**
 * A list of rows that share ONE highlight element. It glides to the hovered or focused row (Motion layoutId, 220ms) and returns
 * to the selected row when the pointer leaves, or fades out if nothing is selected.
 */
export function DropdownList({ children, className, role, selected, active, onActiveChange, start, ...rest }: ProviderProps & { className?: string; role?: string } & Omit<React.HTMLAttributes<HTMLDivElement>, "children">) {
  return (
    <DropdownHighlightProvider selected={selected} active={active} onActiveChange={onActiveChange} start={start}>
      <ListBox className={className} role={role} {...rest}>{children}</ListBox>
    </DropdownHighlightProvider>
  );
}

function ListBox({ children, className, role, ...rest }: { children: React.ReactNode; className?: string; role?: string } & React.HTMLAttributes<HTMLDivElement>) {
  const reset = useHighlightReset();
  return <div className={cn("dd-list", className)} role={role} onPointerLeave={reset} {...rest}>{children}</div>;
}

export function useHighlight(id: string) {
  const ctx = useContext(HlCtx);
  const index = useRowIndex();
  return {
    index,
    style: rowStyle(index),
    on: () => ctx?.setActive(id),
    pointer: { onPointerMove: () => ctx?.setActive(id), onFocus: () => ctx?.setActive(id) },
  };
}

export function DropdownHighlight({ id }: { id: string }) {
  const ctx = useContext(HlCtx);
  const reduced = useReducedMotion();
  if (!ctx) return null;
  const d = reduced ? 0 : (MS.highlight / 1000) * motionScale.value;
  return (
    <AnimatePresence>
      {ctx.shown === id && (
        <motion.span
          layoutId={ctx.layoutId}
          className="dd-hl"
          aria-hidden="true"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ layout: { duration: d, ease: EASE.out }, opacity: { duration: reduced ? MS.reduced / 1000 : 0.15 } }}
        />
      )}
    </AnimatePresence>
  );
}

/* ------------------------------------------------------------------ rows */

export function CheckMark() {
  return (
    <svg className="dd-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="m5 12 5 5 9-10" />
    </svg>
  );
}

export interface ItemContent {
  icon?: React.ReactNode;
  label: React.ReactNode;
  description?: React.ReactNode;
  /** Right side: a count, a badge, a price. */
  meta?: React.ReactNode;
  kbd?: string;
  /** A radio dot on the left (delivery area style). */
  radio?: boolean;
  /** Content between the label and the right side (e.g. swatches). */
  lead?: React.ReactNode;
}

export function ItemBody({ icon, label, description, meta, kbd, radio, lead, indicator }: ItemContent & { indicator?: React.ReactNode }) {
  return (
    <>
      {radio && <span className="dd-radio" aria-hidden="true" />}
      {lead}
      {icon && <span className="dd-tile" aria-hidden="true">{icon}</span>}
      <span className="dd-tx">
        <span>{label}</span>
        {description && <small>{description}</small>}
      </span>
      {meta && <span className="dd-meta">{meta}</span>}
      {kbd && <span className="dd-kbd">{kbd}</span>}
      {indicator}
    </>
  );
}

export function DropdownLabel({ children, className }: { children: React.ReactNode; className?: string }) {
  const i = useRowIndex();
  return <div className={cn("dd-label dd-row", className)} style={rowStyle(i)} role="presentation">{children}</div>;
}

export function DropdownSeparator() {
  return <div className="dd-sep" role="separator" />;
}

/** A non-interactive row (a header block, a search field wrapper) that takes part in the stagger. */
export function DropdownRow({ children, className, index, ...rest }: { children: React.ReactNode; className?: string; index?: number } & React.HTMLAttributes<HTMLDivElement>) {
  const i = useRowIndex();
  return <div className={cn("dd-row", className)} style={rowStyle(index ?? i)} {...rest}>{children}</div>;
}

/** Wraps matched letters in <mark> (bold orange). */
export function HighlightText({ text, query }: { text: string; query: string }) {
  const q = query.trim();
  if (!q) return <>{text}</>;
  const at = text.toLowerCase().indexOf(q.toLowerCase());
  if (at < 0) return <>{text}</>;
  return (
    <>
      {text.slice(0, at)}
      <mark>{text.slice(at, at + q.length)}</mark>
      {text.slice(at + q.length)}
    </>
  );
}

/* ------------------------------------------------------------------ only one dropdown open at a time */

let current: { close: () => void } | null = null;

/**
 * Registers an open dropdown. Opening another one closes this one instantly (no exit animation).
 * Returns the `data-instant` attribute value for the panel.
 */
export function useExclusiveOpen(open: boolean, setOpen: (o: boolean) => void) {
  const [instant, setInstant] = useState(false);
  // After the open animation has played, rows must not animate again (cmdk re-inserts rows while filtering, which would replay it)
  const [settled, setSettled] = useState(false);
  const setRef = useRef(setOpen);
  setRef.current = setOpen;
  useEffect(() => {
    if (!open) {
      setSettled(false);
      return;
    }
    setInstant(false);
    const settle = window.setTimeout(() => setSettled(true), (MS.rowDelay + MS.maxStaggered * MS.rowStagger + MS.row + 60) * motionScale.value);
    const me = {
      close: () => {
        setInstant(true);
        setRef.current(false);
      },
    };
    if (current && current !== me) current.close();
    current = me;
    return () => {
      window.clearTimeout(settle);
      if (current === me) current = null;
    };
  }, [open]);
  return { ...(instant ? { "data-instant": "" } : {}), ...(settled ? { "data-settled": "" } : {}) };
}

/**
 * Soft fade at the top / bottom edge of a scroll area, only where there is more to scroll to (a short list is never faded).
 * Spread the result on the scroll element: <div className="dd-scroll" {...useScrollFades()} />
 */
export function useScrollFades() {
  const el = useRef<HTMLElement | null>(null);
  const update = useCallback(() => {
    const n = el.current;
    if (!n) return;
    n.style.setProperty("--fade-t", n.scrollTop > 2 ? "10px" : "0px");
    n.style.setProperty("--fade-b", n.scrollTop + n.clientHeight < n.scrollHeight - 2 ? "16px" : "0px");
  }, []);
  const ref = useCallback(
    (node: HTMLElement | null) => {
      el.current = node;
      if (!node) return;
      update();
      const ro = new ResizeObserver(update);
      ro.observe(node);
      return () => ro.disconnect();
    },
    [update],
  );
  return { ref, onScroll: update };
}
