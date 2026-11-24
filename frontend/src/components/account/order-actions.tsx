"use client";

import { ArrowCounterClockwise, DotsThree, DownloadSimple, Trash, Truck } from "@/components/ui/icons";
import { Dropdown, DropdownItem, DropdownSeparator } from "@/components/ui/dropdown";
import { useToast } from "@/components/ui/overlays";
import { downloadInvoicePdf } from "@/lib/invoice/download";
import { useCart } from "@/lib/stores";
import { getInvoiceByOrderId } from "@/store/orders";
import type { Order } from "@/types";

/** The "more" menu of an order row: track, download the invoice, buy again, cancel. It flips upward near the bottom of the screen. */
export function OrderActions({ order, canCancel, onCancel }: { order: Order; canCancel: boolean; onCancel: () => void }) {
  const push = useToast((s) => s.push);
  const add = useCart((s) => s.add);

  const download = async () => {
    const inv = await getInvoiceByOrderId(order.id);
    if (!inv) {
      push("This sample order has no invoice yet", "error");
      return;
    }
    try {
      await downloadInvoicePdf(inv);
    } catch {
      push("Could not create the PDF. Please try again.", "error");
    }
  };
  const buyAgain = () => {
    const items = order.items ?? [];
    if (items.length === 0) {
      push("These items are no longer available", "error");
      return;
    }
    items.forEach((i) => add({ productId: i.productId, qty: i.qty }));
    push(`Added ${items.reduce((n, i) => n + i.qty, 0)} item${items.length > 1 || items[0]!.qty > 1 ? "s" : ""} to your cart`);
  };

  return (
    <Dropdown
      align="end"
      width={230}
      aria-label={`Actions for order ${order.id}`}
      trigger={
        <button type="button" className="dd-trigger dd-icon-btn shrink-0" aria-label={`More actions for order ${order.id}`}>
          <DotsThree size="1.25rem" weight="bold" aria-hidden="true" />
        </button>
      }
    >
      <DropdownItem href={`/track?id=${encodeURIComponent(order.id)}`} icon={<Truck size="1rem" />} label="Track order" />
      <DropdownItem icon={<DownloadSimple size="1rem" />} label="Download invoice" onSelect={() => void download()} />
      <DropdownItem icon={<ArrowCounterClockwise size="1rem" />} label="Buy again" onSelect={buyAgain} />
      <DropdownSeparator />
      <DropdownItem danger icon={<Trash size="1rem" />} label="Cancel order" disabled={!canCancel} onSelect={onCancel} />
    </Dropdown>
  );
}
