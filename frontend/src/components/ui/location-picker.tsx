"use client";

import { useEffect, useState } from "react";
import { getDistricts } from "@/lib/api";
import { deliveryFee, etaLabel } from "@/lib/pricing";
import { useLocation } from "@/lib/stores";
import { Button } from "@/components/ui/button";
import { MoneyText } from "@/components/ui/money";
import { Modal } from "@/components/ui/overlays";
import { cn } from "@/lib/utils";
import type { District } from "@/types";

/** "Deliver to" district + area picker, shared by the product page and the cart. Saves into the location store. */
export function LocationPicker({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const loc = useLocation();
  const [list, setList] = useState<District[]>([]);
  const [d, setD] = useState(loc.district);
  const [a, setA] = useState(loc.area);
  useEffect(() => {
    void getDistricts().then(setList);
  }, []);
  useEffect(() => {
    if (open) {
      setD(loc.district);
      setA(loc.area);
    }
  }, [open, loc.district, loc.area]);
  const areas = list.find((x) => x.name === d)?.areas ?? [];
  const field = "w-full rounded-control border border-line bg-surface px-3 py-2.5 text-sm";
  return (
    <Modal open={open} onOpenChange={onOpenChange} title="Deliver to">
      <div className="space-y-3">
        <label className="block text-sm font-medium">District
          <select className={cn(field, "mt-1")} value={d} onChange={(e) => { setD(e.target.value); setA(list.find((x) => x.name === e.target.value)?.areas[0] ?? ""); }}>
            {list.map((x) => <option key={x.name}>{x.name}</option>)}
          </select>
        </label>
        <label className="block text-sm font-medium">Area
          <select className={cn(field, "mt-1")} value={a} onChange={(e) => setA(e.target.value)}>
            {areas.map((x) => <option key={x}>{x}</option>)}
          </select>
        </label>
        <p className="text-sm text-muted">Delivery <MoneyText template="{fee}" money={{ fee: deliveryFee(d) }} /> · {etaLabel(d)}</p>
        <Button className="w-full" onClick={() => { loc.set(d, a || areas[0] || ""); onOpenChange(false); }}>Save location</Button>
      </div>
    </Modal>
  );
}
