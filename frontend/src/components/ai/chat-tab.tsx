"use client";

import Image from "next/image";
import { motion } from "framer-motion";
import { Link } from "next-view-transitions";
import { useEffect, useRef, useState } from "react";
import { askAssistant, getProductsByIds, MOCK_USER } from "@/lib/api";
import { useCart, useLocation } from "@/lib/stores";
import { Money, TakaText } from "@/components/ui/money";
import { Photo } from "@/components/ui/photo";
import { Camera, GalleryIcon, PaperPlaneTilt } from "@/components/ui/icons";
import { useToast } from "@/components/ui/overlays";
import { useAi, type AiMessage } from "@/components/ai/ai-store";
import { cn } from "@/lib/utils";
import type { Order, Product } from "@/types";
import { trackOrder } from "@/lib/api";

const sizeClass = { Small: "text-[13px]", Medium: "text-sm", Large: "text-base" } as const;

function Compare({ products }: { products: Product[] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full text-left text-xs">
        <thead><tr className="bg-page"><th className="p-2">Product</th><th className="p-2">Price</th><th className="p-2">Rating</th><th className="p-2">Return</th></tr></thead>
        <tbody>
          {products.map((p) => (
            <tr key={p.id} className="border-t border-line">
              <td className="p-2 font-medium">{p.title.split(",")[0]}</td>
              <td className="p-2"><Money amount={p.price} /></td>
              <td className="p-2">{p.rating}</td>
              <td className="p-2">{p.returnDays}-day</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function OrderCard({ id }: { id: string }) {
  const [o, setO] = useState<Order | null>(null);
  useEffect(() => {
    void trackOrder("01712345678", id).then(setO);
  }, [id]);
  if (!o) return null;
  return (
    <div className="rounded-lg border border-line bg-surface p-3 text-xs">
      <div className="font-bold">{o.id}</div>
      <div className="text-muted">{o.courier ?? "Courier pending"} · {o.status.replace(/-/g, " ")}</div>
      <div className="mt-1">Pay the rider <Money amount={o.codAmount} className="font-bold text-brand" /></div>
    </div>
  );
}

function Cards({ ids, compare, accent }: { ids: string[]; compare?: boolean; accent: string }) {
  const [products, setProducts] = useState<Product[]>([]);
  const [showCompare, setShowCompare] = useState(false);
  const add = useCart((s) => s.add);
  const push = useToast((s) => s.push);
  useEffect(() => {
    void getProductsByIds(ids).then(setProducts);
  }, [ids]);
  return (
    <div className="space-y-2">
      {products.map((p) => (
        <div key={p.id} className="flex gap-3 rounded-lg border border-line bg-surface p-2">
          <Photo src={p.images?.[0]} alt={p.title} label={p.title} sizes="64px" className="size-16 shrink-0 rounded-md" />
          <div className="min-w-0 flex-1">
            <a href={`/p/${p.slug}`} className="line-clamp-2 text-xs font-semibold hover:underline">{p.title}</a>
            <div className="mt-0.5 flex items-center justify-between gap-2">
              <Money amount={p.price} className="text-sm font-bold" />
              <button type="button" onClick={() => { add({ productId: p.id, qty: 1 }); push("Added to cart"); }} className="rounded-md px-2.5 py-1 text-xs font-semibold text-white" style={{ background: accent }}>Add to cart</button>
            </div>
          </div>
        </div>
      ))}
      {compare && products.length > 1 && (
        <>
          <button type="button" onClick={() => setShowCompare((s) => !s)} className="rounded-full border border-line bg-surface px-3 py-1 text-xs font-semibold">{showCompare ? "Hide comparison" : "Show comparison"}</button>
          {showCompare && <Compare products={products} />}
        </>
      )}
    </div>
  );
}

function Bubble({ m, accent, size }: { m: AiMessage; accent: string; size: keyof typeof sizeClass }) {
  const mine = m.role === "user";
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2, ease: "easeOut" }} className={cn("flex", mine ? "justify-end" : "justify-start")}>
      <div className={cn("max-w-[88%] space-y-2 rounded-2xl px-3.5 py-2.5", sizeClass[size], mine ? "text-white" : "bg-page text-ink")} style={mine ? { background: accent } : undefined}>
        {m.image && <Image unoptimized src={m.image} alt="Your photo" width={240} height={160} className="h-auto max-h-40 w-auto rounded-lg" />}
        {m.text && <p><TakaText>{m.text}</TakaText></p>}
        {m.reply?.productIds && m.reply.productIds.length > 0 && <Cards ids={m.reply.productIds} compare={m.reply.compare} accent={accent} />}
        {m.reply?.orderId && <OrderCard id={m.reply.orderId} />}
      </div>
    </motion.div>
  );
}

export function ChatTab() {
  const { messages, addMessage, settings } = useAi();
  const loc = useLocation();
  const [text, setText] = useState("");
  const [typing, setTyping] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const camRef = useRef<HTMLInputElement>(null);
  const galRef = useRef<HTMLInputElement>(null);
  const first = MOCK_USER.name.split(" ")[0];

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, typing]);

  const send = async (msg: string, image?: string) => {
    if (!msg.trim() && !image) return;
    addMessage({ id: `u${Date.now()}`, role: "user", text: msg, image, at: new Date().toISOString() });
    setText("");
    setTyping(true);
    const reply = await askAssistant(msg, image);
    setTyping(false);
    const t = settings.style === "Short" ? reply.text.split(". ")[0] ?? reply.text : reply.text;
    addMessage({ id: `a${Date.now()}`, role: "assistant", text: t.endsWith(".") || t.endsWith("?") ? t : `${t}.`, reply, at: new Date().toISOString() });
  };

  const onFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    const r = new FileReader();
    r.onload = () => void send("", String(r.result));
    r.readAsDataURL(f);
  };

  const chips = ["Try with a sample photo", "Show last time's earbuds again", "Eid gift for my mother", "Where is my order?"];

  return (
    <div className="flex h-full flex-col">
      <div className="border-b border-line px-4 py-2 text-xs text-muted">
        Shopping as <b className="text-ink">{first}</b> · Address: {loc.area}, {loc.district} · <Link href="/account/orders" className="font-semibold underline">Change</Link>
      </div>
      <div className="flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
        <div className={cn("rounded-2xl bg-page px-3.5 py-2.5", sizeClass[settings.textSize])}>
          <p><b>Welcome back, {first}!</b> Take a photo, pick one from your gallery, or just type, and I&apos;ll show you the best matching products. Last time you were looking at earbuds.</p>
        </div>
        {messages.length === 0 && (
          <div className="flex flex-wrap gap-2">
            {chips.map((c) => (
              <button key={c} type="button" onClick={() => void send(c === "Try with a sample photo" ? "Find earbuds" : c === "Show last time's earbuds again" ? "Show earbuds" : c, c === "Try with a sample photo" ? "/images/landing/earbuds-hero.jpg" : undefined)} className="rounded-full border border-line bg-surface px-3 py-1.5 text-xs font-semibold hover:border-ink">{c}</button>
            ))}
          </div>
        )}
        {messages.map((m) => <Bubble key={m.id} m={m} accent={settings.accent} size={settings.textSize} />)}
        {typing && <div className="flex gap-1 rounded-2xl bg-page px-4 py-3 w-fit" aria-label="Freya AI is typing">{[0, 1, 2].map((i) => <span key={i} className="size-2 animate-bounce rounded-full bg-muted" style={{ animationDelay: `${i * 120}ms` }} />)}</div>}
        <div ref={endRef} />
      </div>
      <div className="border-t border-line p-3">
        <form onSubmit={(e) => { e.preventDefault(); void send(text); }} className="flex items-center gap-2">
          <input ref={camRef} type="file" accept="image/*" capture="environment" hidden onChange={onFile} />
          <input ref={galRef} type="file" accept="image/*" hidden onChange={onFile} />
          <button type="button" onClick={() => camRef.current?.click()} aria-label="Take a photo" className="flex size-10 shrink-0 items-center justify-center rounded-full text-white" style={{ background: settings.accent }}><Camera size={20} aria-hidden="true" /></button>
          <button type="button" onClick={() => galRef.current?.click()} aria-label="Choose from gallery" className="flex size-10 shrink-0 items-center justify-center rounded-full border border-line"><GalleryIcon size={20} aria-hidden="true" /></button>
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Type what you're looking for…" aria-label="Message" className="min-w-0 flex-1 rounded-full border border-line bg-surface px-4 py-2.5 text-sm" />
          <button type="submit" aria-label="Send" className="flex size-10 shrink-0 items-center justify-center rounded-full bg-strong text-white"><PaperPlaneTilt size={20} weight="fill" aria-hidden="true" /></button>
        </form>
        <p className="mt-2 text-center text-[11px] text-muted">AI can make mistakes. Check price and stock on the product page.</p>
      </div>
    </div>
  );
}
