"use client";

import { ViewAllButton } from "@/components/ui/ViewAllButton";
import * as Popover from "@radix-ui/react-popover";
import { useEffect, useRef, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { ArrowRight, ChevronDown } from "@/components/ui/icons";
import { DropdownHighlight, DropdownLabel, DropdownList, useExclusiveOpen, useHighlight, rowStyle } from "@/components/ui/dropdown/parts";
import { MS, motionScale } from "@/components/ui/dropdown/motion";
import { cn } from "@/lib/utils";

export interface MegaCategory {
  id: string;
  label: string;
  href: string;
  icon: React.ReactNode;
  count?: string | number;
  /** The right side, shown while this category is active. */
  columns: { heading: string; links: { label: string; href: string }[] }[];
  promo: { kicker: string; title: string; href: string; cta?: string };
}

/**
 * The "All categories" mega menu. Left: the categories (the hovered one stays active). Right: two sub-category columns and a promo
 * card, which cross-fade and slide 8px when another category is hovered. Opens on click and on hover (120ms intent delay); closes
 * 200ms after the pointer has left both the trigger and the panel.
 */
export function MegaMenu({
  categories,
  children,
  heading = "Shop by category",
  className,
  open: openProp,
  onOpenChange,
  triggerProps,
}: {
  categories: MegaCategory[];
  /** The trigger label, e.g. "All categories". */
  children: React.ReactNode;
  heading?: string;
  className?: string;
  open?: boolean;
  onOpenChange?: (o: boolean) => void;
  /** Extra props for the trigger button (data attributes, hover/focus handlers). */
  triggerProps?: React.ComponentProps<"button"> & Record<`data-${string}`, string | undefined>;
}) {
  const [innerOpen, setInnerOpen] = useState(false);
  const open = openProp ?? innerOpen;
  const setOpen = (o: boolean) => {
    if (openProp === undefined) setInnerOpen(o);
    onOpenChange?.(o);
  };
  const [activeId, setActiveId] = useState(categories[0]?.id ?? "");
  const timer = useRef<number>(0);
  const byKeyboard = useRef(false);
  const instant = useExclusiveOpen(open, setOpen);
  const rows = useRef<(HTMLAnchorElement | null)[]>([]);

  useEffect(() => () => window.clearTimeout(timer.current), []);
  const enter = (e: React.PointerEvent) => {
    if (e.pointerType !== "mouse") return;
    window.clearTimeout(timer.current);
    if (!open) timer.current = window.setTimeout(() => setOpen(true), MS.megaIntent * motionScale.value);
  };
  const leave = (e: React.PointerEvent) => {
    if (e.pointerType !== "mouse") return;
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setOpen(false), MS.megaLeave * motionScale.value);
  };

  const onListKey = (e: React.KeyboardEvent) => {
    const i = rows.current.findIndex((r) => r === document.activeElement);
    const go = (n: number) => {
      const next = (n + categories.length) % categories.length;
      rows.current[next]?.focus();
      setActiveId(categories[next]!.id);
    };
    if (e.key === "ArrowDown") { e.preventDefault(); go(i + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); go(i - 1); }
    else if (e.key === "Home") { e.preventDefault(); go(0); }
    else if (e.key === "End") { e.preventDefault(); go(categories.length - 1); }
  };

  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger asChild>
        <button
          type="button"
          {...triggerProps}
          className={cn("dd-trigger", className)}
          aria-haspopup="true"
          onPointerEnter={enter}
          onPointerLeave={leave}
          onKeyDown={(e) => { byKeyboard.current = e.key === "Enter" || e.key === " " || e.key === "ArrowDown"; }}
        >
          {children}
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          data-popover=""
          {...instant}
          className="dd-panel dd-mega"
          sideOffset={8}
          collisionPadding={16}
          align="start"
          onPointerEnter={enter}
          onPointerLeave={leave}
          onOpenAutoFocus={(e) => {
            if (byKeyboard.current) {
              e.preventDefault();
              rows.current[0]?.focus();
            } else e.preventDefault(); // opened by hover or click: do not steal focus
            byKeyboard.current = false;
          }}
        >
          <nav className="dd-mega-left" aria-label={heading} onKeyDown={onListKey}>
            <DropdownLabel>{heading}</DropdownLabel>
            <DropdownList selected={activeId} start={1}>
              {categories.map((c, i) => (
                <MegaRow key={c.id} cat={c} active={c.id === activeId} onActive={() => setActiveId(c.id)} refFn={(el) => { rows.current[i] = el; }} />
              ))}
            </DropdownList>
          </nav>
          <div className="dd-mega-right">
            {categories.map((c) => (
              <div key={c.id} className="dd-mega-pane" data-on={c.id === activeId ? "true" : "false"} aria-hidden={c.id !== activeId} inert={c.id !== activeId}>
                {c.columns.map((col, k) => (
                  <div key={col.heading} className="dd-mega-col dd-row" style={rowStyle(2 + k)}>
                    <h6>{col.heading}</h6>
                    {col.links.map((l) => (
                      <Link key={l.label} href={l.href} onClick={() => setOpen(false)}>{l.label}</Link>
                    ))}
                    {k === c.columns.length - 1 && (
                      <ViewAllButton href={c.href} size="sm" onClick={() => setOpen(false)} />
                    )}
                  </div>
                ))}
                <Link href={c.promo.href} className="dd-promo dd-row" style={rowStyle(4)} onClick={() => setOpen(false)}>
                  <div>
                    <small>{c.promo.kicker}</small>
                    <b>{c.promo.title}</b>
                  </div>
                  <span>{c.promo.cta ?? "Shop now"} <ArrowRight size="0.875rem" aria-hidden="true" /></span>
                </Link>
              </div>
            ))}
          </div>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

function MegaRow({ cat, active, onActive, refFn }: { cat: MegaCategory; active: boolean; onActive: () => void; refFn: (el: HTMLAnchorElement | null) => void }) {
  const h = useHighlight(cat.id);
  return (
    <Link
      ref={refFn}
      href={cat.href}
      className="dd-item dd-row"
      style={h.style}
      data-active={active ? "true" : undefined}
      onPointerMove={() => { h.pointer.onPointerMove(); onActive(); }}
      onFocus={() => { h.pointer.onFocus(); onActive(); }}
    >
      <DropdownHighlight id={cat.id} />
      <span className="dd-tile" aria-hidden="true">{cat.icon}</span>
      <span className="dd-tx"><span>{cat.label}</span></span>
      {cat.count !== undefined && <span className="dd-meta">{cat.count}</span>}
      <ArrowRight size="0.875rem" className="dd-meta" aria-hidden="true" />
    </Link>
  );
}
