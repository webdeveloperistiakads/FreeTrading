"use client";

import * as Select from "@radix-ui/react-select";
import { useRef, useState } from "react";
import { ChevronDown } from "@/components/ui/icons";
import { CheckMark, DropdownHighlight, DropdownLabel, DropdownList, DropdownSeparator, ItemBody, useExclusiveOpen, useHighlight, useScrollFades, type ItemContent } from "@/components/ui/dropdown/parts";
import { MS, motionScale } from "@/components/ui/dropdown/motion";
import { cn } from "@/lib/utils";

export interface SelectOption extends Omit<ItemContent, "label"> {
  value: string;
  label: string;
  disabled?: boolean;
  /** Plain text for the trigger, if different from the label. */
  triggerLabel?: string;
}

/** Single choice with a check mark (sort, variant, delivery area, search scope). Radix Select: listbox / option, aria-selected, type-ahead. */
export function DropdownSelect({
  value,
  onValueChange,
  options,
  placeholder = "Select",
  variant = "pill",
  prefix,
  icon,
  width = "min",
  panelWidth,
  label,
  footer,
  align = "start",
  radio,
  name,
  disabled,
  className,
  renderValue,
  "aria-label": ariaLabel,
}: {
  value: string;
  onValueChange: (v: string) => void;
  options: SelectOption[];
  placeholder?: string;
  /** field = 48px form field, pill = compact button, plain = just the children you style yourself */
  variant?: "field" | "pill" | "plain";
  /** Text before the value in the trigger, e.g. "Sort:" */
  prefix?: string;
  icon?: React.ReactNode;
  /** "trigger" = as wide as the trigger; "min" = at least 240px */
  width?: "trigger" | "min";
  /** Fixed panel width in px (e.g. 270 for the search scope). */
  panelWidth?: number;
  /** A small heading above the options (e.g. "Search in"). */
  label?: string;
  /** A note under the options (e.g. the delivery fee line). */
  footer?: React.ReactNode;
  align?: "start" | "center" | "end";
  /** Radio dots instead of check marks (delivery area). */
  radio?: boolean;
  name?: string;
  disabled?: boolean;
  className?: string;
  renderValue?: (o: SelectOption | undefined) => React.ReactNode;
  "aria-label"?: string;
}) {
  const [open, setOpen] = useState(false);
  const selecting = useRef(false);
  const instant = useExclusiveOpen(open, setOpen);
  const current = options.find((o) => o.value === value);
  const fades = useScrollFades();

  return (
    <Select.Root
      value={value}
      onValueChange={(v) => {
        selecting.current = true; // the panel closes a moment later, so the check mark can draw
        onValueChange(v);
      }}
      open={open}
      onOpenChange={(o) => {
        if (!o && selecting.current) {
          selecting.current = false;
          window.setTimeout(() => setOpen(false), MS.selectCloseDelay * motionScale.value);
          return;
        }
        setOpen(o);
      }}
      name={name}
      disabled={disabled}
    >
      <Select.Trigger aria-label={ariaLabel} className={cn("dd-trigger", variant === "field" ? "dd-field" : variant === "pill" ? "dd-pill" : undefined, className)} data-open={open || undefined}>
        {icon}
        {renderValue ? (
          renderValue(current)
        ) : (
          <span className={current ? undefined : "dd-ph"}>
            {prefix && <span className="dd-lbl">{prefix} </span>}
            {current ? (current.triggerLabel ?? current.label) : placeholder}
          </span>
        )}
        <ChevronDown size="1rem" className="dd-chev" aria-hidden="true" />
      </Select.Trigger>
      <Select.Portal>
        <Select.Content
          data-select=""
          data-width={width}
          {...instant}
          className="dd-panel"
          style={panelWidth ? { width: panelWidth, minWidth: panelWidth } : undefined}
          position="popper"
          sideOffset={8}
          collisionPadding={8}
          align={align}
          onKeyDown={(e) => {
            if (e.key === "Tab") setOpen(false); // Tab closes
          }}
        >
          <Select.Viewport className="dd-scroll" {...fades}>
            <DropdownList selected={value}>
              {label ? <DropdownLabel>{label}</DropdownLabel> : null}
              {options.map((o) => (
                <Option key={o.value} option={o} radio={radio} />
              ))}
            </DropdownList>
          </Select.Viewport>
          {footer && <div className="dd-foot">{footer}</div>}
        </Select.Content>
      </Select.Portal>
    </Select.Root>
  );
}

function Option({ option, radio }: { option: SelectOption; radio?: boolean }) {
  const h = useHighlight(option.value);
  const { value, label, disabled, triggerLabel: _t, ...content } = option;
  void _t;
  return (
    <Select.Item value={value} disabled={disabled} textValue={label} className="dd-item dd-row" style={h.style} {...h.pointer}>
      <DropdownHighlight id={value} />
      <ItemBody
        {...content}
        radio={radio}
        label={<Select.ItemText>{label}</Select.ItemText>}
        indicator={radio ? undefined : <Select.ItemIndicator><CheckMark /></Select.ItemIndicator>}
      />
    </Select.Item>
  );
}

export { DropdownSeparator };
