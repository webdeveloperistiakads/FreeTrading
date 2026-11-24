"use client";

import "./forms.css";

/** Checkbox, Radio and Switch: a real hidden input plus the drawn control. */
type Base = Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> & { label: React.ReactNode };

export function Checkbox({ label, className, ...rest }: Base) {
  return (
    <label className={`ff-check ${className ?? ""}`}>
      <input type="checkbox" {...rest} />
      <span className="ff-mark" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg></span>
      <span>{label}</span>
    </label>
  );
}

export function Radio({ label, className, card, ...rest }: Base & { card?: boolean }) {
  const inner = (
    <label className={`ff-check ${className ?? ""}`}>
      <input type="radio" {...rest} />
      <span className="ff-mark radio" aria-hidden="true" />
      <span>{label}</span>
    </label>
  );
  return card ? <div className="ff-radio-card">{inner}</div> : inner;
}

export function Switch({ label, className, ...rest }: Base) {
  return (
    <label className={`ff-check ${className ?? ""}`}>
      <input type="checkbox" role="switch" {...rest} />
      <span className="ff-track" aria-hidden="true" />
      <span>{label}</span>
    </label>
  );
}
