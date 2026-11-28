import type { StaffTicketThread } from "@/lib/api/support";
import { cn } from "@/lib/utils";

/** The messages of one ticket, oldest first. Used by the customer and the staff desk. */
export function Thread({ messages }: { messages: StaffTicketThread["messages"] }) {
  return (
    <ol className="space-y-3" aria-label="Messages">
      {messages.map((m) => (
        <li key={m.id} className={cn("rounded-card border border-line p-4", m.author_type === "staff" ? "bg-brand-soft" : "bg-surface")}>
          <p className="flex flex-wrap justify-between gap-2 text-xs text-muted">
            <b className="text-ink">{m.author_name}</b>
            <time dateTime={m.created_at}>{new Date(m.created_at).toLocaleString("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Dhaka" })}</time>
          </p>
          <p className="mt-1.5 whitespace-pre-wrap text-sm">{m.body}</p>
          {m.attachment_urls.length > 0 && (
            <p className="mt-2 flex flex-wrap gap-3">
              {m.attachment_urls.map((u, i) => <a key={u} href={u} target="_blank" rel="noopener noreferrer" className="text-sm font-semibold text-brand underline">Photo {i + 1}</a>)}
            </p>
          )}
        </li>
      ))}
    </ol>
  );
}
