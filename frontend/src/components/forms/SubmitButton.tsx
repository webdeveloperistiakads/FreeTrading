"use client";

import "./forms.css";

export type FormStatus = "idle" | "loading" | "success" | "error";

/** Primary action: idle, loading (spinner, locked, same width), success (green, check draws). Never double-submits. */
export function SubmitButton({ status = "idle", labels, icon, block, className, ...rest }: Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "children"> & { status?: FormStatus; labels: { idle: string; loading?: string; success?: string }; icon?: React.ReactNode; block?: boolean }) {
  const busy = status === "loading" || status === "success";
  return (
    <button type="submit" className={`ff-btn ff-btn-primary ${block ? "ff-btn-block" : ""} ${className ?? ""}`} data-status={status === "idle" || status === "error" ? undefined : status} aria-busy={status === "loading"} {...rest} disabled={busy || rest.disabled}>
      {status === "loading" ? (<><span className="ff-spin" aria-hidden="true" />{labels.loading ?? labels.idle}</>)
        : status === "success" ? (<><svg className="ff-tick" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>{labels.success ?? labels.idle}</>)
        : (<>{labels.idle}{icon && <span className="ff-arr inline-grid">{icon}</span>}</>)}
    </button>
  );
}

/** Secondary and ghost buttons share the same size and motion. */
export function Button({ variant = "secondary", block, className, ...rest }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost"; block?: boolean }) {
  return <button type="button" className={`ff-btn ff-btn-${variant} ${block ? "ff-btn-block" : ""} ${className ?? ""}`} {...rest} />;
}
