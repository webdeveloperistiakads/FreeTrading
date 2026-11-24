"use client";

import type { Icon } from "@phosphor-icons/react";
import "./forms.css";

/** Surface card with the orange top line, 3rem icon badge, title, subtitle and an optional status pill. */
export function FormCard({ icon: Ico, title, subtitle, badge, children, className }: { icon?: Icon; title: string; subtitle?: string; badge?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={`ff-card ${className ?? ""}`}>
      <header className="ff-card-head">
        {Ico && <span className="ff-card-ico"><Ico size="1.5rem" weight="bold" aria-hidden="true" /></span>}
        <div className="min-w-0">
          <h2 className="ff-card-title">{title}</h2>
          {subtitle && <p className="ff-card-sub">{subtitle}</p>}
        </div>
        {badge && <span className="ff-badge"><i aria-hidden="true" />{badge}</span>}
      </header>
      {children}
    </section>
  );
}

/** Two columns (one under 760px); give a child className="ff-full" to span both. Always minmax(0, 1fr). */
export function FormGrid({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={`ff-grid ${className ?? ""}`}>{children}</div>;
}
