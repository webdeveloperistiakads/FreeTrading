"use client";

import type { Icon } from "@phosphor-icons/react";
import "./forms.css";

/** 2 to 3 modes; a pill slides under the active tab (transform only). */
export function SegmentedTabs<T extends string>({ tabs, value, onChange, label }: { tabs: { value: T; label: string; icon?: Icon }[]; value: T; onChange: (v: T, el: HTMLElement) => void; label: string }) {
  const i = Math.max(0, tabs.findIndex((t) => t.value === value));
  return (
    <div className="ff-tabs" role="tablist" aria-label={label} style={{ "--n": tabs.length, "--i": i } as React.CSSProperties}>
      <span className="ff-tabs-pill" aria-hidden="true" />
      {tabs.map((t, k) => (
        <button
          key={t.value}
          type="button"
          role="tab"
          aria-selected={value === t.value}
          tabIndex={value === t.value ? 0 : -1}
          className="ff-tab"
          onClick={(e) => onChange(t.value, e.currentTarget)}
          onKeyDown={(e) => {
            if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
            e.preventDefault();
            const n = (k + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length;
            const el = e.currentTarget.parentElement?.querySelectorAll<HTMLElement>("[role=tab]")[n];
            onChange(tabs[n]!.value, el ?? e.currentTarget);
            el?.focus();
          }}
        >
          {t.icon && <t.icon size="1.1rem" aria-hidden="true" />}{t.label}
        </button>
      ))}
    </div>
  );
}
