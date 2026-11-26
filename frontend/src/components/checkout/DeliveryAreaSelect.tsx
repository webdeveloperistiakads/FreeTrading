"use client";

import { useId } from "react";
import { Buildings, GlobeHemisphereEast, Info } from "@/components/ui/icons";
import { DropdownSelect, type SelectOption } from "@/components/ui/dropdown";
import { Money } from "@/components/ui/money";
import { zoneFee, type Zone } from "@/lib/pricing";
import { useDeliveryZone } from "@/lib/stores";
import "./delivery-area.css";

const OPTIONS: (SelectOption & { zone: Zone; short: string })[] = [
  { zone: "inside", value: "inside", label: "Inside Dhaka", short: "Arrives in 1–2 days", description: "Dhaka city · arrives in 1–2 days", icon: <Buildings size="1rem" />, meta: <b style={{ color: "var(--ink)" }}>৳{zoneFee("inside")}</b> },
  { zone: "outside", value: "outside", label: "Outside Dhaka", short: "Arrives in 3–5 days", description: "All other districts · arrives in 3–5 days", icon: <GlobeHemisphereEast size="1rem" />, meta: <b style={{ color: "var(--ink)" }}>৳{zoneFee("outside")}</b> },
];

/**
 * "Delivery area": exactly two choices, built on the shared DropdownSelect (radio style). The value lives in one shared store
 * (useDeliveryZone), so the cart and the checkout always agree.
 */
export function DeliveryAreaSelect({ value, onChange }: { value?: Zone; onChange?: (zone: Zone) => void } = {}) {
  const [stored, setStored] = useDeliveryZone();
  // Checkout controls it (the address decides the zone); the cart uses the shared saved choice.
  const zone = value ?? stored;
  const setZone = (next: Zone) => {
    setStored(next);
    onChange?.(next);
  };
  const id = useId();
  return (
    <div className="dsel">
      <div className="dsel-lbl" id={`${id}-label`}>
        Delivery area <small>Choose where we deliver</small>
      </div>
      <DropdownSelect
        aria-label="Delivery area"
        variant="field"
        width="trigger"
        radio
        value={zone}
        onValueChange={(v) => setZone(v as Zone)}
        options={OPTIONS.map(({ zone: _z, short: _s, ...o }) => ({ ...o, tag: undefined }))}
        renderValue={(o) => {
          const cur = OPTIONS.find((x) => x.value === o?.value) ?? OPTIONS[0]!;
          return (
            <>
              <span className="dico">{cur.icon}</span>
              <span className="dtxt">
                <b>{cur.label}</b>
                <small>{cur.short}</small>
              </span>
              <span className="dfee"><Money amount={zoneFee(cur.zone)} /></span>
            </>
          );
        }}
        footer={<><Info size="1rem" aria-hidden="true" />One delivery fee per order. Paid to the rider in cash.</>}
      />
    </div>
  );
}
