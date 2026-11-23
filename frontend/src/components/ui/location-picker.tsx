"use client";

import { useEffect, useState } from "react";
import { getDistricts } from "@/lib/api";
import { deliveryFee, etaLabel } from "@/lib/pricing";
import { useLocation } from "@/lib/stores";
import { Button } from "@/components/ui/button";
import { MoneyText } from "@/components/ui/money";
import { Modal } from "@/components/ui/overlays";
import { AreaCombobox, DistrictCombobox } from "@/components/ui/location-fields";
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
  return (
    <Modal open={open} onOpenChange={onOpenChange} title="Deliver to">
      <div className="space-y-3">
        <div className="text-sm font-medium">District
          <div className="mt-1">
            <DistrictCombobox districts={list} value={d} onValueChange={(v) => { setD(v); setA(list.find((x) => x.name === v)?.areas[0] ?? ""); }} />
          </div>
        </div>
        <div className="text-sm font-medium">Area
          <div className="mt-1"><AreaCombobox areas={areas} value={a} onValueChange={setA} /></div>
        </div>
        <p className="text-sm text-muted">Delivery <MoneyText template="{fee}" money={{ fee: deliveryFee(d) }} /> · {etaLabel(d)}</p>
        <Button className="w-full" onClick={() => { loc.set(d, a || areas[0] || ""); onOpenChange(false); }}>Save location</Button>
      </div>
    </Modal>
  );
}
