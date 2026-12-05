"use client";

import { useState } from "react";
import { listInventory, setStock, type InventoryItem } from "@/lib/api/seller";
import { toPath } from "@/lib/api/catalog";
import { Select, TextInput } from "@/components/forms";
import { Button } from "@/components/ui/button";
import { Photo } from "@/components/ui/photo";
import { EmptyState, StatusChip } from "@/components/ui/primitives";
import { PageHead, useAction, useLoad } from "./parts";

const REASONS = [
  { value: "restock", label: "New stock" },
  { value: "manual", label: "Correction" },
];

function Row({ item, onSaved }: { item: InventoryItem; onSaved: (item: InventoryItem) => void }) {
  const [stock, setValue] = useState(String(item.stock));
  const [reason, setReason] = useState("restock");
  const { busy, run } = useAction();
  const number = Number(stock);
  const changed = stock !== "" && number !== item.stock;
  return (
    <li data-sku={item.sku} className="grid items-end gap-3 p-4 md:grid-cols-[3.5rem_minmax(0,1fr)_7rem_11rem_auto]">
      <Photo src={toPath(item.image_url)} alt="" sizes="56px" className="size-14 self-center rounded-lg" />
      <div className="min-w-0 self-center">
        <div className="line-clamp-1 font-semibold">{item.product_name}</div>
        <div className="text-xs text-muted">{item.variant_name} · {item.sku}</div>
        <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
          <span>{item.available} available · {item.reserved} held for orders</span>
          {item.low && <StatusChip tone="danger">Running low</StatusChip>}
        </div>
      </div>
      <TextInput label="On the shelf" inputMode="numeric" value={stock} onChange={(e) => setValue(e.target.value.replace(/\D/g, ""))} />
      <Select label="Why" value={reason} onValueChange={setReason} options={REASONS} />
      <Button size="sm" disabled={!changed || busy !== null} loading={busy === "save"}
        onClick={() => void run("save", async () => { const fresh = await setStock(item.variant_id, number, reason as "restock" | "manual"); setValue(String(fresh.stock)); onSaved(fresh); }, "Stock saved")}>Save</Button>
    </li>
  );
}

export function InventoryView() {
  const { data, setData, placeholder } = useLoad(listInventory);
  const { busy, run } = useAction();
  return (
    <>
      <PageHead title="Inventory" text="What is running out comes first." />
      {placeholder}
      {data && (data.items.length === 0 ? <EmptyState title="No stock to manage" body="Your products' variants appear here." /> : (
        <ul className="divide-y divide-line overflow-hidden rounded-card border border-line bg-surface">
          {data.items.map((item) => <Row key={item.variant_id} item={item} onSaved={(fresh) => setData({ ...data, items: data.items.map((x) => (x.variant_id === fresh.variant_id ? fresh : x)) })} />)}
        </ul>
      ))}
      {data?.next_cursor && (
        <Button variant="outline" loading={busy === "more"} onClick={() => void run("more", async () => {
          const next = await listInventory(data.next_cursor!);
          setData({ items: [...data.items, ...next.items], next_cursor: next.next_cursor });
        })}>Load more</Button>
      )}
    </>
  );
}
