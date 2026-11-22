"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Drawer, Modal, useToast } from "@/components/ui/overlays";
import { QuantityStepper, SegmentedControl } from "@/components/ui/primitives";

export function DevInteractive() {
  const [qty, setQty] = useState(1);
  const [seg, setSeg] = useState<"All" | "Electronics" | "Fashion">("All");
  const [drawer, setDrawer] = useState(false);
  const [modal, setModal] = useState(false);
  const push = useToast((s) => s.push);
  return (
    <div className="flex flex-wrap items-center gap-4">
      <QuantityStepper value={qty} onChange={setQty} max={3} />
      <SegmentedControl label="Demo filter" options={["All", "Electronics", "Fashion"] as const} value={seg} onChange={setSeg} />
      <Button variant="outline" onClick={() => setDrawer(true)}>Open drawer</Button>
      <Button variant="outline" onClick={() => setModal(true)}>Open modal</Button>
      <Button variant="outline" onClick={() => push("Added to cart")}>Toast</Button>
      <Drawer open={drawer} onOpenChange={setDrawer} title="Drawer">
        <p className="p-5 text-sm text-muted">Drawer content.</p>
      </Drawer>
      <Modal open={modal} onOpenChange={setModal} title="Modal">
        <p className="text-sm text-muted">Modal content.</p>
      </Modal>
    </div>
  );
}
