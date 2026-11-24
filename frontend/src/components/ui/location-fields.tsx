"use client";

import { useMemo } from "react";
import { MapPin } from "@/components/ui/icons";
import { DropdownCombobox, type ComboOption } from "@/components/ui/dropdown";
import { site } from "@/config/site";
import { isDhakaCity } from "@/lib/pricing";
import type { District } from "@/types";

/** District picker: all 64 districts, searchable. Dhaka shows a green fee tag, the others a muted one. */
export function DistrictCombobox({ districts, value, onValueChange, className }: { districts: District[]; value: string; onValueChange: (v: string) => void; className?: string }) {
  const options = useMemo<ComboOption[]>(
    () =>
      districts.map((d) => ({
        value: d.name,
        label: d.name,
        meta: isDhakaCity(d.name) ? <span className="dd-tag-ok">৳{site.deliveryFee.dhaka}</span> : <span className="dd-meta">৳{site.deliveryFee.outside}</span>,
      })),
    [districts],
  );
  return (
    <DropdownCombobox
      aria-label="District"
      className={className}
      icon={<MapPin size="1.125rem" className="text-brand" aria-hidden="true" />}
      placeholder="Choose a district"
      searchPlaceholder="Search district"
      emptyText="No district found"
      value={value}
      onValueChange={onValueChange}
      options={options}
    />
  );
}

/** Area / thana picker: lists the areas of the chosen district. */
export function AreaCombobox({ areas, value, onValueChange, disabled, className }: { areas: string[]; value: string; onValueChange: (v: string) => void; disabled?: boolean; className?: string }) {
  const options = useMemo<ComboOption[]>(() => areas.map((a) => ({ value: a, label: a })), [areas]);
  return (
    <DropdownCombobox
      aria-label="Area or thana"
      className={className}
      placeholder="Choose an area"
      searchPlaceholder="Search area"
      emptyText="No area found"
      disabled={disabled}
      value={value}
      onValueChange={onValueChange}
      options={options}
    />
  );
}
