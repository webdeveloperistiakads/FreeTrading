"use client";

import "./forms.css";

/** Replaces the form after submit: green ring with ripple, drawn check, title, message, optional ticket pill and buttons. */
export function FormSuccess({ title, message, ticket, children }: { title?: string; message: string; ticket?: string; children?: React.ReactNode }) {
  return (
    <div className="ff-success" role="status">
      <span className="ff-success-ring">
        <span className="ff-success-dot"><svg className="ff-tick" width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg></span>
      </span>
      {title && <h3 className="text-[1.375rem] font-extrabold">{title}</h3>}
      <p className="max-w-[26rem] text-[0.95rem] text-muted">{message}</p>
      {ticket && <span className="ff-ticket">{ticket}</span>}
      {children && <div className="mt-3 flex flex-wrap justify-center gap-3">{children}</div>}
    </div>
  );
}
