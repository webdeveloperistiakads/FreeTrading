"use client";

import * as DM from "@radix-ui/react-dropdown-menu";
import { useId, useState } from "react";
import { Link } from "@/lib/view-transitions";
import { DropdownHighlight, DropdownList, ItemBody, useExclusiveOpen, useHighlight, type ItemContent } from "@/components/ui/dropdown/parts";
import { cn } from "@/lib/utils";

/**
 * Action menu (account menu, order actions). Radix handles focus, keyboard (Enter/Space/ArrowDown opens, arrows, Home/End,
 * type-ahead, Escape, Tab), collision flipping (data-side) and the menu / menuitem roles. The look and motion are the shared ones.
 */
export function Dropdown({
  trigger,
  children,
  align = "start",
  width,
  open: openProp,
  onOpenChange,
  className,
  "aria-label": ariaLabel,
}: {
  /** One element (a button): it receives the trigger props. */
  trigger: React.ReactElement;
  children: React.ReactNode;
  align?: "start" | "center" | "end";
  width?: number | string;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  className?: string;
  "aria-label"?: string;
}) {
  const [innerOpen, setInnerOpen] = useState(false);
  const open = openProp ?? innerOpen;
  const setOpen = (o: boolean) => {
    if (openProp === undefined) setInnerOpen(o);
    onOpenChange?.(o);
  };
  const instant = useExclusiveOpen(open, setOpen);
  return (
    <DM.Root open={open} onOpenChange={setOpen} modal={false}>
      <DM.Trigger asChild>{trigger}</DM.Trigger>
      <DM.Portal>
        <DM.Content
          data-menu=""
          {...instant}
          aria-label={ariaLabel}
          className={cn("dd-panel", className)}
          sideOffset={8}
          collisionPadding={8}
          align={align}
          loop
          style={{ width }}
        >
          <DropdownList>{children}</DropdownList>
        </DM.Content>
      </DM.Portal>
    </DM.Root>
  );
}

export interface DropdownItemProps extends ItemContent {
  onSelect?: (e: Event) => void;
  disabled?: boolean;
  danger?: boolean;
  /** Orange icon tile (the current item). */
  active?: boolean;
  /** Render as a link. */
  href?: string;
  /** Render as another element you provide as the only child. */
  asChild?: boolean;
  textValue?: string;
  className?: string;
  children?: React.ReactNode;
}

export function DropdownItem({ onSelect, disabled, danger, active, asChild, href, textValue, className, children, ...content }: DropdownItemProps) {
  const id = useId();
  const h = useHighlight(id);
  if (href) {
    return (
      <DM.Item asChild onSelect={onSelect} disabled={disabled} textValue={textValue ?? (typeof content.label === "string" ? content.label : undefined)}>
        <Link href={href} className={cn("dd-item dd-row", className)} style={h.style} data-danger={danger ? "" : undefined} data-active={active ? "true" : undefined} {...h.pointer}>
          <DropdownHighlight id={id} />
          <ItemBody {...content} />
        </Link>
      </DM.Item>
    );
  }
  return (
    <DM.Item
      className={cn("dd-item dd-row", className)}
      style={h.style}
      onSelect={onSelect}
      disabled={disabled}
      asChild={asChild}
      textValue={textValue ?? (typeof content.label === "string" ? content.label : undefined)}
      data-danger={danger ? "" : undefined}
      data-active={active ? "true" : undefined}
      {...h.pointer}
    >
      {asChild ? (
        children
      ) : (
        <>
          <DropdownHighlight id={id} />
          <ItemBody {...content} />
        </>
      )}
    </DM.Item>
  );
}
