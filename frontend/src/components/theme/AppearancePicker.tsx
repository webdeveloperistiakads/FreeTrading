"use client";

import { Check, Desktop, Moon, Sun } from "@phosphor-icons/react";
import { SegmentedTabs } from "@/components/forms";
import { centerOf, useThemeChoice, type Choice } from "./useThemeChoice";
import "./theme.css";

const cards: { value: Choice; label: string; sub: string }[] = [
  { value: "light", label: "Light", sub: "Bright and clean" },
  { value: "dark", label: "Dark", sub: "Easy on the eyes" },
  { value: "system", label: "Auto", sub: "Match my device" },
];

/**
 * "Appearance": three cards with a mini page preview (account menu, account settings). On phones the same choice is
 * the 3-way segmented control with a hint line.
 */
export function AppearancePicker({ className }: { className?: string }) {
  const { mounted, choice, resolved, apply } = useThemeChoice();
  const active = mounted ? choice : "dark";
  const move = (e: React.KeyboardEvent, i: number) => {
    if (!["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp"].includes(e.key)) return;
    e.preventDefault();
    const n = (i + (e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : cards.length - 1)) % cards.length;
    const target = e.currentTarget.parentElement?.children[n] as HTMLElement | undefined;
    apply(cards[n]!.value, centerOf(target));
    target?.focus();
  };
  return (
    <div className={`ap ${className ?? ""}`}>
      <span className="ap-label" id="ap-label">Appearance</span>
      <div className="ap-row max-sm:!hidden" role="radiogroup" aria-labelledby="ap-label">
        {cards.map((c, i) => (
          <button key={c.value} type="button" role="radio" aria-checked={active === c.value} tabIndex={active === c.value ? 0 : -1} className="ap-card" onClick={(e) => apply(c.value, centerOf(e.currentTarget))} onKeyDown={(e) => move(e, i)}>
            <span className="ap-prev" data-k={c.value}><i className="pv-bar" /><i className="pv-line" /><i className="pv-line" /><i className="pv-card" /></span>
            <b>{c.label}</b>
            <small>{c.sub}</small>
            <span className="ap-check" aria-hidden="true"><Check size="0.7rem" weight="bold" /></span>
          </button>
        ))}
      </div>
      <div className="grid gap-1.5 sm:hidden">
        <SegmentedTabs label="Appearance" value={active} onChange={(v, el) => apply(v, centerOf(el))} tabs={[{ value: "light", label: "Light", icon: Sun }, { value: "dark", label: "Dark", icon: Moon }, { value: "system", label: "Auto", icon: Desktop }]} />
        <span className="ap-hint">{active === "system" ? `Follows your phone. Right now it is using ${resolved === "dark" ? "Dark" : "Light"}.` : "Saved on this device."}</span>
      </div>
    </div>
  );
}
