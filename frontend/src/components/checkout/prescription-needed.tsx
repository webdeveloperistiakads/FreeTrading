"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/overlays";
import { PrescriptionUpload } from "@/components/pharmacy/PrescriptionUpload";
import { Link } from "@/lib/view-transitions";

/** Shown at checkout while a medicine in the cart has no approved prescription. */
export function PrescriptionNeeded({ onCheck }: { onCheck: () => void }) {
  const [open, setOpen] = useState(false);
  const [sent, setSent] = useState(false);
  return (
    <div className="space-y-3 rounded-card border border-line bg-surface p-4">
      <p className="text-sm">
        {sent
          ? "Your prescription is with our pharmacist. We send an SMS when it is checked; after approval you can place this order."
          : "Upload your prescription. A pharmacist checks it, and after approval you can place this order. Your cart stays as it is."}
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" onClick={() => setOpen(true)}>Upload prescription</Button>
        <Button type="button" variant="outline" onClick={onCheck}>Check again</Button>
        <Link href="/account/prescriptions" className="text-sm font-semibold text-brand underline">My prescriptions</Link>
      </div>
      <Modal open={open} onOpenChange={setOpen} title="Upload prescription">
        <div className="max-h-[70vh] overflow-y-auto">
          <PrescriptionUpload mode="attach" onSent={() => { setSent(true); onCheck(); }} />
        </div>
      </Modal>
    </div>
  );
}
