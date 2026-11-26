"use client";

import { ArrowCounterClockwise, DotsThree, DownloadSimple, Trash, Truck } from "@/components/ui/icons";
import { Dropdown, DropdownItem, DropdownSeparator } from "@/components/ui/dropdown";
import { useToast } from "@/components/ui/overlays";
import { downloadServerInvoice, fetchOrder } from "@/lib/api/orders";
import { useCart } from "@/lib/stores";
import type { Order } from "@/types";

/** The "more" menu of an order row: track, download the invoice, buy again, cancel. It flips upward near the bottom of the screen. */
export function OrderActions({ order, canCancel, onCancel }: { order: Order; canCancel: boolean; onCancel: () => void }) {
  const push = useToast((s) => s.push);
  const add = useCart((s) => s.add);

  const download = async () => {
    try {
      await downloadServerInvoice(order.id);
    } catch (error) {
      push(error instanceof Error ? error.message : "Could not get the invoice. Please try again.", "error");
    }
  };
  const buyAgain = async () => {
    try {
      const detail = await fetchOrder(order.id);
      const items = detail.seller_orders.flatMap((p) => p.items);
      const results = await Promise.all(items.map((i) => add({ productId: i.product_id, variantId: i.variant_id, qty: i.qty })));
      const failed = results.filter((r) => !r.ok);
      if (failed.length === items.length) push("These items are not available right now", "error");
      else if (failed.length) push("Some items were added. Others are not available.", "error");
      else push("Added to your cart");
    } catch (error) {
      push(error instanceof Error ? error.message : "Could not add the items.", "error");
    }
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
      <DropdownItem icon={<ArrowCounterClockwise size="1rem" />} label="Buy again" onSelect={() => void buyAgain()} />
      <DropdownSeparator />
      <DropdownItem danger icon={<Trash size="1rem" />} label="Cancel order" disabled={!canCancel} onSelect={onCancel} />
    </Dropdown>
  );
}
