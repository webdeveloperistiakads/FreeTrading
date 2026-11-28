import { Check, X } from "@phosphor-icons/react/ssr";

export const Tick = ({ ok }: { ok: boolean }) => (ok ? <Check size="1rem" weight="bold" className="mt-1 shrink-0 text-[var(--ok)]" aria-hidden="true" /> : <X size="1rem" weight="bold" className="mt-1 shrink-0 text-[var(--danger-c)]" aria-hidden="true" />);
