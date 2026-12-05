"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { ArrowClockwise, Printer, DownloadSimple } from "@/components/ui/icons";
import { InvoiceSheet } from "@/components/invoice/InvoiceSheet";
import { downloadInvoicePdf } from "@/lib/invoice/download";
import { useToast } from "@/components/ui/overlays";
import { useSiteInfo } from "@/components/site-info";
import type { InvoiceDocument } from "@/lib/invoice/model";
import "./invoice.css";

/**
 * Print + Download PDF buttons.
 * Print mounts a clean copy of the invoice in #inv-print-root and marks <html class="inv-printing">; the print stylesheet then
 * hides everything else, so only the invoice prints, on A4, with no animation, header or buttons.
 * Download PDF builds a real vector PDF; the PDF library is loaded only on the first click.
 */
export function InvoiceActions({ invoice, size = "md", onDownload }: { invoice: InvoiceDocument; size?: "md" | "sm"; onDownload?: () => Promise<void> }) {
  const [printing, setPrinting] = useState(false);
  const [busy, setBusy] = useState(false);
  const company = useSiteInfo();

  useEffect(() => {
    if (!printing) return;
    const html = document.documentElement;
    html.classList.add("inv-printing");
    const done = () => {
      html.classList.remove("inv-printing");
      setPrinting(false);
    };
    window.addEventListener("afterprint", done, { once: true });
    const id = requestAnimationFrame(() => requestAnimationFrame(() => window.print()));
    return () => {
      cancelAnimationFrame(id);
      window.removeEventListener("afterprint", done);
      html.classList.remove("inv-printing");
    };
  }, [printing]);

  const download = async () => {
    setBusy(true);
    try {
      // A real order downloads the PDF the server made.
      await (onDownload ? onDownload() : downloadInvoicePdf(invoice, company));
    } catch (e) {
      console.error(e);
      useToast.getState().push("Could not create the PDF. Please try again.", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="inv-actions">
      <button type="button" className="inv-btn inv-btn-ghost" onClick={() => setPrinting(true)} style={size === "sm" ? { height: 36 } : undefined}>
        <Printer size={18} aria-hidden="true" />
        Print
      </button>
      <button type="button" className="inv-btn inv-btn-primary" onClick={() => void download()} disabled={busy} aria-busy={busy} style={size === "sm" ? { height: 36 } : undefined}>
        {busy ? <ArrowClockwise size={18} className="inv-spin" aria-hidden="true" /> : <DownloadSimple size={18} aria-hidden="true" />}
        {busy ? "Preparing PDF…" : "Download PDF"}
      </button>
      {printing && createPortal(<div id="inv-print-root"><InvoiceSheet invoice={invoice} /></div>, document.body)}
    </div>
  );
}
