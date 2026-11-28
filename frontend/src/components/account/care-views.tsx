"use client";

/** My account, Phase 7: returns, reviews, support tickets and prescriptions. */
import { useCallback, useEffect, useRef, useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { EmptyState, StatusChip } from "@/components/ui/primitives";
import { FilePick, Select, TextArea, TextInput } from "@/components/forms";
import { usePages, when } from "@/components/admin/kit";
import { PrescriptionUpload } from "@/components/pharmacy/PrescriptionUpload";
import { ReturnChip, ReturnPanel } from "@/components/returns/ReturnPanel";
import { Stars } from "@/components/product/reviews-panel";
import { useAction, useLoad } from "@/components/seller/parts";
import { Thread } from "@/components/support/Thread";
import { newIdempotencyKey } from "@/lib/place-order";
import { fetchMyReviews, fetchReviewable, uploadReviewPhoto, writeReview, type ReviewableItem } from "@/lib/api/engagement";
import { fetchPrescription, fetchPrescriptions, type PrescriptionStatus } from "@/lib/api/pharmacy";
import { fetchReturn, fetchReturnable, fetchReturns, NEEDS_PHOTOS, REASONS, requestReturn, uploadReturnPhoto, type ReturnableItem, type ReturnReason } from "@/lib/api/returns";
import { fetchThread, fetchTickets, replyToTicket, TICKET_STATUS } from "@/lib/api/support";
import { Link } from "@/lib/view-transitions";

const Title = ({ children, text }: { children: string; text: string }) => (
  <div>
    <h1 className="text-[1.875rem] md:text-[2.25rem]">{children}</h1>
    <p className="text-muted">{text}</p>
  </div>
);
const day = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "Asia/Dhaka" });
const PICTURES = ["image/jpeg", "image/png"];

/** Up to `max` photos, each uploaded as soon as it is chosen. */
function Photos({ upload, keys, onChange, required, max = 5 }: { upload: (file: File, onProgress: (p: number) => void) => Promise<string>; keys: { key: string; name: string }[]; onChange: (keys: { key: string; name: string }[]) => void; required?: boolean; max?: number }) {
  const [progress, setProgress] = useState<number | null>(null);
  const { run } = useAction();
  return (
    <div className="grid gap-2">
      {keys.map((k) => (
        <p key={k.key} className="flex items-center justify-between gap-3 rounded-lg bg-page px-3 py-2 text-sm">
          <span className="truncate">{k.name}</span>
          <button type="button" className="font-semibold text-brand underline" onClick={() => onChange(keys.filter((x) => x.key !== k.key))}>Remove</button>
        </p>
      ))}
      {keys.length < max && (
        <FilePick label={keys.length ? "Add another photo" : "Photos"} required={required && keys.length === 0} optional={!required} accept={PICTURES} maxMB={5} file="" busy={progress !== null}
          hint={progress !== null ? `${Math.round(progress)}% uploaded` : "JPG or PNG"}
          onPick={(file) => void run("photo", async () => {
            setProgress(0);
            try {
              const key = await upload(file, setProgress);
              onChange([...keys, { key, name: file.name }]);
            } finally {
              setProgress(null);
            }
          })} />
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- returns */
function ReturnForm({ item, onDone }: { item: ReturnableItem; onDone: (number: string) => void }) {
  const [qty, setQty] = useState("1");
  const reasons = (Object.keys(REASONS) as ReturnReason[]).filter((r) => {
    const fault = r === "damaged" || r === "wrong_item" || r === "not_as_described";
    if (item.is_medicine) return r === "damaged" && item.last_day_for_faults !== null;
    return fault ? item.last_day_for_faults !== null : item.last_day_for_change_of_mind !== null;
  });
  const [reason, setReason] = useState<ReturnReason>(reasons[0]!);
  const [description, setDescription] = useState("");
  const [photos, setPhotos] = useState<{ key: string; name: string }[]>([]);
  const [resolution, setResolution] = useState("refund");
  const [method, setMethod] = useState("bkash");
  const key = useRef(newIdempotencyKey());
  const { busy, run } = useAction();
  const needsPhoto = NEEDS_PHOTOS.includes(reason);
  const missing = needsPhoto && photos.length === 0;
  return (
    <form noValidate className="grid max-h-[70vh] gap-4 overflow-y-auto p-0.5" onSubmit={(e) => {
      e.preventDefault();
      if (missing) return;
      void run("send", async () => {
        const made = await requestReturn({
          seller_order_number: item.seller_order_number,
          items: [{ order_item_id: item.order_item_id, qty: Number(qty) }],
          reason,
          description,
          photo_keys: photos.map((p) => p.key),
          resolution: resolution as "refund",
          refund_method: method as "bkash",
        }, key.current);
        onDone(made.number);
      }, "Return requested");
    }}>
      <p className="text-sm text-muted">{item.name}{item.is_medicine && " · medicine can only be returned when it arrived damaged"}</p>
      {item.qty > 1 && <Select label="How many" value={qty} onValueChange={setQty} options={Array.from({ length: item.qty }, (_, i) => ({ value: String(i + 1), label: String(i + 1) }))} />}
      <Select label="Why are you returning it?" required value={reason} onValueChange={(v) => setReason(v as ReturnReason)} options={reasons.map((r) => ({ value: r, label: REASONS[r] }))} />
      <TextArea label="Tell us more" optional maxLength={1000} value={description} onChange={(e) => setDescription(e.target.value)} />
      <Photos upload={uploadReturnPhoto} keys={photos} onChange={setPhotos} required={needsPhoto} />
      <Select label="What do you want?" value={resolution} onValueChange={setResolution} options={[{ value: "refund", label: "My money back" }, { value: "replacement", label: "A replacement" }]} />
      {resolution === "refund" && <Select label="Refund to" value={method} onValueChange={setMethod} options={[{ value: "bkash", label: "bKash" }, { value: "nagad", label: "Nagad" }, { value: "bank", label: "Bank" }, { value: "cash", label: "Cash" }]} />}
      <div className="flex justify-end"><Button type="submit" loading={busy === "send"} disabled={missing || busy !== null}>Ask for return</Button></div>
    </form>
  );
}

export function MyReturns() {
  const returnable = useLoad(fetchReturnable);
  const { items, placeholder, moreButton, reload } = usePages(fetchReturns);
  const [picked, setPicked] = useState<ReturnableItem | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const loadOne = useCallback(() => (open ? fetchReturn(open) : Promise.resolve(null)), [open]);
  const one = useLoad(loadOne);
  return (
    <div className="space-y-8">
      <Title text="Refunds are paid within 10 days of an approved return.">Returns &amp; refunds</Title>
      <section aria-labelledby="can-return" className="space-y-3">
        <h2 id="can-return" className="text-[1.25rem]">Items you can return</h2>
        {returnable.data ? returnable.data.length === 0 ? <p className="text-sm text-muted">Nothing can be returned right now. Delivered items appear here for the days of their return window.</p> : (
          <ul className="divide-y divide-line rounded-card border border-line bg-surface">
            {returnable.data.map((i) => (
              <li key={i.order_item_id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                <span className="text-sm"><b className="block">{i.name} × {i.qty}</b><span className="text-muted">{i.seller_order_number} · delivered {day(i.delivered_at)} · return until {day(i.last_day_for_faults ?? i.last_day_for_change_of_mind!)}</span></span>
                <Button size="sm" variant="outline" onClick={() => setPicked(i)}>Return item</Button>
              </li>
            ))}
          </ul>
        ) : returnable.placeholder}
      </section>
      <section aria-labelledby="my-returns" className="space-y-3">
        <h2 id="my-returns" className="text-[1.25rem]">My returns</h2>
        {placeholder ?? (items.length === 0 ? <p className="text-sm text-muted">You have not asked for a return.</p> : (
          <ul className="divide-y divide-line rounded-card border border-line bg-surface">
            {items.map((r) => (
              <li key={r.number} className="flex flex-wrap items-center justify-between gap-3 p-4">
                <span className="text-sm"><b className="block">{r.number}</b><span className="text-muted">{r.items.map((i) => i.name).join(", ")} · {when(r.created_at)}{r.refund_total_poisha > 0 && ` · refund ${r.refund_total_display}`}</span></span>
                <span className="flex items-center gap-3"><ReturnChip status={r.status} /><Button size="sm" variant="ghost" onClick={() => setOpen(r.number)}>View</Button></span>
              </li>
            ))}
          </ul>
        ))}
        {moreButton}
      </section>
      {open && <div className="rounded-card border border-line p-4">{one.data && one.data.number === open ? <ReturnPanel data={one.data} /> : one.placeholder}</div>}
      <Modal open={picked !== null} onOpenChange={(o) => !o && setPicked(null)} title="Return an item">
        {picked && <ReturnForm key={picked.order_item_id} item={picked} onDone={(number) => { setPicked(null); setOpen(number); void reload(); void returnable.reload(); }} />}
      </Modal>
    </div>
  );
}

/* ---------------------------------------------------------------- reviews */
function ReviewForm({ item, onDone }: { item: ReviewableItem; onDone: () => void }) {
  const [rating, setRating] = useState("5");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [photos, setPhotos] = useState<{ key: string; name: string }[]>([]);
  const { busy, run } = useAction();
  return (
    <form noValidate className="grid max-h-[70vh] gap-4 overflow-y-auto p-0.5" onSubmit={(e) => {
      e.preventDefault();
      void run("send", async () => {
        await writeReview(item.product_id, { order_item_id: item.order_item_id, rating: Number(rating), title, body, photo_keys: photos.map((p) => p.key) });
        onDone();
      }, "Thank you for your review");
    }}>
      <p className="text-sm text-muted">{item.product_name}</p>
      <Select label="Stars" required value={rating} onValueChange={setRating} options={[5, 4, 3, 2, 1].map((n) => ({ value: String(n), label: `${n} of 5` }))} />
      <TextInput label="Title" optional maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} />
      <TextArea label="Your review" optional maxLength={2000} value={body} onChange={(e) => setBody(e.target.value)} />
      <Photos upload={uploadReviewPhoto} keys={photos} onChange={setPhotos} />
      <div className="flex justify-end"><Button type="submit" loading={busy === "send"} disabled={busy !== null}>Publish review</Button></div>
    </form>
  );
}

export function MyReviews() {
  const waiting = useLoad(fetchReviewable);
  const { items, placeholder, moreButton, reload } = usePages(fetchMyReviews);
  const [picked, setPicked] = useState<ReviewableItem | null>(null);
  return (
    <div className="space-y-8">
      <Title text="One review for each delivered item. Your short name is shown with it.">My reviews</Title>
      <section aria-labelledby="to-review" className="space-y-3">
        <h2 id="to-review" className="text-[1.25rem]">Waiting for your review</h2>
        {waiting.data ? waiting.data.length === 0 ? <p className="text-sm text-muted">Nothing to review. Delivered items appear here.</p> : (
          <ul className="divide-y divide-line rounded-card border border-line bg-surface">
            {waiting.data.map((i) => (
              <li key={i.order_item_id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                <span className="text-sm"><b className="block">{i.product_name}</b><span className="text-muted">{i.order_number} · delivered {day(i.delivered_at)}</span></span>
                <Button size="sm" onClick={() => setPicked(i)}>Write a review</Button>
              </li>
            ))}
          </ul>
        ) : waiting.placeholder}
      </section>
      <section aria-labelledby="written" className="space-y-3">
        <h2 id="written" className="text-[1.25rem]">Written</h2>
        {placeholder ?? (items.length === 0 ? <p className="text-sm text-muted">You have not written a review yet.</p> : (
          <ul className="space-y-3">
            {items.map((r) => (
              <li key={r.id} className="space-y-1.5 rounded-card border border-line bg-surface p-4">
                <p className="flex flex-wrap items-center justify-between gap-2 text-sm"><Link href={`/p/${r.product_slug}`} className="font-semibold text-brand">{r.product_name}</Link><span className="text-xs text-muted">{day(r.created_at)}</span></p>
                <Stars n={r.rating} />
                <p className="text-sm">{r.title && <b>{r.title} </b>}{r.body}</p>
                {r.hidden && <p className="text-xs font-semibold text-danger">Hidden by Freya: it is not shown in the shop.</p>}
                {r.seller_reply && <p className="rounded-lg bg-page p-3 text-sm"><b>Reply from the shop:</b> {r.seller_reply}</p>}
              </li>
            ))}
          </ul>
        ))}
        {moreButton}
      </section>
      <Modal open={picked !== null} onOpenChange={(o) => !o && setPicked(null)} title="Write a review">
        {picked && <ReviewForm key={picked.order_item_id} item={picked} onDone={() => { setPicked(null); void reload(); void waiting.reload(); }} />}
      </Modal>
    </div>
  );
}

/* ---------------------------------------------------------------- support */
function MyThread({ number, onChange }: { number: string; onChange: () => void }) {
  const load = useCallback(() => fetchThread(number), [number]);
  const { data, setData, placeholder } = useLoad(load);
  const [reply, setReply] = useState("");
  const { busy, run } = useAction();
  if (!data || data.ticket.number !== number) return placeholder;
  return (
    <section aria-label={`Ticket ${number}`} className="space-y-4 rounded-card border border-line p-4">
      <h2 className="text-[1.25rem]">{number} · {data.ticket.topic}</h2>
      <Thread messages={data.messages} />
      {data.ticket.status === "closed" ? <p className="text-sm text-muted">This ticket is closed. <Link href="/contact" className="font-semibold text-brand underline">Open a new one</Link>.</p> : (
        <form className="grid gap-3" onSubmit={(e) => {
          e.preventDefault();
          if (reply.trim().length < 2) return;
          void run("send", async () => { setData(await replyToTicket(number, reply.trim())); setReply(""); onChange(); }, "Sent");
        }}>
          <TextArea label="Your answer" maxLength={3000} value={reply} onChange={(e) => setReply(e.target.value)} />
          <div className="flex justify-end"><Button type="submit" loading={busy === "send"} disabled={reply.trim().length < 2 || busy !== null}>Send</Button></div>
        </form>
      )}
    </section>
  );
}

export function MyTickets() {
  const { items, placeholder, moreButton, reload } = usePages(fetchTickets);
  const [open, setOpen] = useState<string | null>(null);
  return (
    <div className="space-y-6">
      <Title text="Messages you sent us while logged in, and our answers.">Support tickets</Title>
      {placeholder ?? (items.length === 0 ? <EmptyState title="No tickets yet" body="Send us a message and it appears here." action={<ButtonLink href="/contact">Contact us</ButtonLink>} /> : (
        <ul className="divide-y divide-line rounded-card border border-line bg-surface">
          {items.map((t) => (
            <li key={t.number} className="flex flex-wrap items-center justify-between gap-3 p-4">
              <span className="text-sm"><b className="block">{t.number} · {t.topic}</b><span className="line-clamp-1 text-muted">{t.message}</span></span>
              <span className="flex items-center gap-3"><StatusChip tone={t.status === "waiting_customer" ? "brand" : t.status === "open" ? "warning" : "success"}>{TICKET_STATUS[t.status]}</StatusChip><Button size="sm" variant="ghost" onClick={() => setOpen(t.number)}>View</Button></span>
            </li>
          ))}
        </ul>
      ))}
      {moreButton}
      {open && <MyThread key={open} number={open} onChange={() => void reload()} />}
    </div>
  );
}

/* ---------------------------------------------------------------- prescriptions */
const RX: Record<PrescriptionStatus, [string, "warning" | "success" | "danger" | "neutral"]> = {
  pending: ["Being checked", "warning"],
  approved: ["Approved", "success"],
  rejected: ["Not approved", "danger"],
  expired: ["Expired", "neutral"],
};

export function MyPrescriptions() {
  const { items, placeholder, moreButton, reload } = usePages(fetchPrescriptions);
  const [files, setFiles] = useState<{ id: string; urls: string[] } | null>(null);
  const { busy, run } = useAction();
  useEffect(() => setFiles(null), [items.length]);
  return (
    <div className="space-y-6">
      <Title text="Only you and our pharmacists can see these.">My prescriptions</Title>
      <div className="max-w-xl"><PrescriptionUpload mode="attach" onSent={() => void reload()} /></div>
      {placeholder ?? (items.length === 0 ? <p className="text-sm text-muted">You have not sent a prescription.</p> : (
        <ul className="divide-y divide-line rounded-card border border-line bg-surface">
          {items.map((p) => (
            <li key={p.id} className="space-y-2 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="text-sm"><b className="block">{p.patient_name}</b><span className="text-muted">Sent {day(p.created_at)} · {p.pages} page{p.pages === 1 ? "" : "s"}{p.status === "approved" && p.expires_on && ` · valid until ${day(p.expires_on)}`}</span></span>
                <span className="flex items-center gap-3"><StatusChip tone={RX[p.status][1]}>{RX[p.status][0]}</StatusChip><Button size="sm" variant="ghost" loading={busy === p.id} onClick={() => void run(p.id, async () => setFiles({ id: p.id, urls: (await fetchPrescription(p.id)).file_urls }))}>View files</Button></span>
              </div>
              {p.rejection_reason && <p className="text-sm text-danger">{p.rejection_reason}</p>}
              {files?.id === p.id && (
                <p className="flex flex-wrap gap-3 text-sm">
                  {files.urls.length === 0 ? <span className="text-muted">The files were removed.</span> : files.urls.map((u, i) => <a key={u} href={u} target="_blank" rel="noopener noreferrer" className="font-semibold text-brand underline">Page {i + 1}</a>)}
                </p>
              )}
            </li>
          ))}
        </ul>
      ))}
      {moreButton}
    </div>
  );
}
