"use client";

import { openChat } from "./client";

/** Any element that opens the Freya AI chat (the widget listens for ft-open-chat). */
export function ChatButton({ children, className, ...rest }: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type="button" className={className} onClick={openChat} {...rest}>
      {children}
    </button>
  );
}
