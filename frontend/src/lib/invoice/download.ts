import type { InvoiceDocument } from "@/lib/invoice/model";

/** Freya-Invoice-INV-2026-004218.pdf */
export const invoiceFileName = (inv: Pick<InvoiceDocument, "invoiceNo">) => `Freya-Invoice-${inv.invoiceNo}.pdf`;

/** Builds the PDF in the browser and saves it. The PDF library (about 1 MB) is only imported here, on the first click. */
export async function downloadInvoicePdf(invoice: InvoiceDocument): Promise<void> {
  const [{ pdf }, { InvoicePdf }] = await Promise.all([import("@react-pdf/renderer"), import("@/components/invoice/InvoicePdf")]);
  const blob = await pdf(InvoicePdf({ invoice })).toBlob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = invoiceFileName(invoice);
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
