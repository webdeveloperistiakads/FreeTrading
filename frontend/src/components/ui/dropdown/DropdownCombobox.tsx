"use client";

import * as Popover from "@radix-ui/react-popover";
import { Command } from "cmdk";
import { useId, useState } from "react";
import { ChevronDown, MagnifyingGlass } from "@/components/ui/icons";
import { CheckMark, DropdownHighlight, DropdownHighlightProvider, DropdownRow, HighlightText, ItemBody, rowStyle, useExclusiveOpen, useHighlight, useHighlightReset, useScrollFades, type ItemContent } from "@/components/ui/dropdown/parts";
import { MS, motionScale } from "@/components/ui/dropdown/motion";
import { cn } from "@/lib/utils";

export interface ComboOption extends Omit<ItemContent, "label"> {
  value: string;
  label: string;
  /** Extra words that also match the search. */
  keywords?: string[];
  disabled?: boolean;
}

/**
 * Searchable list (district, area / thana, any long list). A popover with a cmdk command palette inside: combobox + listbox + option
 * roles, arrow keys, Home/End, Enter, type to filter. The matching letters are highlighted in bold orange and the highlight moves to
 * the first match.
 */
export function DropdownCombobox({
  value,
  onValueChange,
  options,
  placeholder = "Select",
  searchPlaceholder = "Search",
  emptyText = "Nothing found",
  icon,
  variant = "field",
  width = "trigger",
  align = "start",
  disabled,
  className,
  "aria-label": ariaLabel,
}: {
  value: string;
  onValueChange: (v: string) => void;
  options: ComboOption[];
  placeholder?: string;
  searchPlaceholder?: string;
  emptyText?: string;
  icon?: React.ReactNode;
  variant?: "field" | "pill";
  width?: "trigger" | "min";
  align?: "start" | "center" | "end";
  disabled?: boolean;
  className?: string;
  "aria-label"?: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState<string | null>(null);
  const instant = useExclusiveOpen(open, setOpen);
  const listId = useId();
  const current = options.find((o) => o.value === value);
  const fades = useScrollFades();

  const handleOpen = (o: boolean) => {
    setOpen(o);
    if (o) {
      setQuery("");
      setActive(current ? current.label : null);
    }
  };
  const pick = (o: ComboOption) => {
    onValueChange(o.value);
    window.setTimeout(() => setOpen(false), MS.selectCloseDelay * motionScale.value); // the check draws first
  };

  return (
    <Popover.Root open={open} onOpenChange={handleOpen}>
      <Popover.Trigger asChild disabled={disabled}>
        <button
          type="button"
          role="combobox"
          aria-haspopup="listbox"
          aria-expanded={open}
          aria-controls={listId}
          aria-label={ariaLabel}
          className={cn("dd-trigger", variant === "field" ? "dd-field" : "dd-pill", className)}
        >
          {icon}
          <span className={current ? undefined : "dd-ph"}>{current ? current.label : placeholder}</span>
          <ChevronDown size="1rem" className="dd-chev" aria-hidden="true" />
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          data-popover=""
          data-width={width}
          {...instant}
          className="dd-panel"
          sideOffset={8}
          collisionPadding={8}
          align={align}
          onKeyDown={(e) => {
            if (e.key === "Tab") setOpen(false); // Tab closes
          }}
        >
          <Command
            label={ariaLabel ?? searchPlaceholder}
            loop
            shouldFilter
            filter={(v, s) => (v.toLowerCase().includes(s.trim().toLowerCase()) ? 1 : 0)}
            value={active ?? ""}
            onValueChange={(v) => setActive(v)}
          >
            <DropdownRow className="dd-search" index={0}>
              <MagnifyingGlass size="1rem" aria-hidden="true" />
              <Command.Input value={query} onValueChange={setQuery} placeholder={searchPlaceholder} aria-label={searchPlaceholder} autoFocus />
            </DropdownRow>
            <Command.List id={listId} className="dd-scroll" {...fades}>
              <Command.Empty className="dd-empty">{emptyText}</Command.Empty>
              <DropdownHighlightProvider start={1} selected={current?.label ?? null} active={active} onActiveChange={setActive}>
                <ComboRows>
                  {options.map((o) => (
                    <ComboItem key={o.value} option={o} query={query} selected={o.value === value} onPick={() => pick(o)} />
                  ))}
                </ComboRows>
              </DropdownHighlightProvider>
            </Command.List>
          </Command>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

/** cmdk's group: its rows must be direct children of it, so cmdk can re-sort them while filtering. */
function ComboRows({ children }: { children: React.ReactNode }) {
  const reset = useHighlightReset();
  return <Command.Group className="dd-list" onPointerLeave={reset}>{children}</Command.Group>;
}

function ComboItem({ option, query, selected, onPick }: { option: ComboOption; query: string; selected: boolean; onPick: () => void }) {
  const h = useHighlight(option.label);
  const { value: _v, label, keywords, disabled, ...content } = option;
  void _v;
  return (
    <Command.Item
      value={label}
      keywords={keywords}
      disabled={disabled}
      onSelect={onPick}
      className="dd-item dd-row"
      style={rowStyle(h.index)}
      data-chosen={selected ? "true" : undefined}
      {...h.pointer}
    >
      <DropdownHighlight id={label} />
      <ItemBody {...content} label={<HighlightText text={label} query={query} />} indicator={selected ? <CheckMark /> : undefined} />
    </Command.Item>
  );
}
