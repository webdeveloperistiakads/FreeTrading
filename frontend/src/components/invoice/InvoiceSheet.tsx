"use client";

import { Logo } from "@/components/brand/Logo";
import { useSiteInfo } from "@/components/site-info";
import { invoiceCompanyLines, vatIncluded, vatPercent } from "@/lib/company";
import { amountInWords } from "@/lib/invoice/amountInWords";
import { code128 } from "@/lib/invoice/barcode";
import { fmtNum, formatPhone, invoiceDateLabel, paymentWords, zoneLabel, type InvoiceDocument } from "@/lib/invoice/model";
import { signatureFont } from "@/components/invoice/signature-font";
import "./invoice.css";

function Tk({ n, className }: { n: number; className?: string }) {
  return (
    <span className={className}>
      {n < 0 && "−"}
      <span className="taka">৳</span>
      {fmtNum(n)}
    </span>
  );
}

export function Barcode({ value }: { value: string }) {
  const { bars, modules } = code128(value);
  return (
    <svg className="inv-barcode" viewBox={`0 0 ${modules} 1`} preserveAspectRatio="none" role="img" aria-label={`Barcode ${value}`}>
      {bars.map(([x, w]) => (
        <rect key={x} x={x} y={0} width={w} height={1} fill="#15181d" />
      ))}
    </svg>
  );
}

const delay = (s: number) => ({ animationDelay: `${s}s` });

/**
 * The invoice paper. Pure markup from an InvoiceDocument (white in both themes). `grandTotal` lets the animation wrapper count the
 * total up. The `.inv-reveal` / stamp / signature animations only run inside an `.inv-printer.go` wrapper.
 */
export function InvoiceSheet({ invoice: inv, grandTotal }: { invoice: InvoiceDocument; grandTotal?: number }) {
  const company = useSiteInfo();
  const vat = inv.vatRateBps ?? null;
  const shown = grandTotal ?? inv.total;
  const phone = formatPhone(inv.customer.phone);
  const cancelled = inv.status === "cancelled";
  return (
    <div className="inv-sheet" data-invoice={inv.invoiceNo}>
      <div className="inv-band" />
      <div className="inv-in">
        <div className="inv-top inv-reveal" style={delay(1.0)}>
          <div>
            <div className="inv-brand">
              <Logo size="lg" tone="ink" />
            </div>
            <div className="inv-legal">
              {invoiceCompanyLines(company, vat !== null).map((line) => <span key={line}>{line}<br /></span>)}
            </div>
          </div>
          <div className="inv-doc">
            <h3>INVOICE</h3>
            <div className="inv-copy">Original · Customer copy</div>
          </div>
        </div>

        <div className="inv-meta inv-reveal" style={delay(1.15)}>
          <div><span className="inv-lab">Invoice no.</span><b>{inv.invoiceNo}</b></div>
          <div><span className="inv-lab">Invoice date</span><b>{invoiceDateLabel(inv.issuedAt)}</b></div>
          <div><span className="inv-lab">Order no.</span><b>{inv.orderNo}</b></div>
          <div><span className="inv-lab">Payment status</span><span className={`inv-status inv-status-${inv.status}`}>{paymentWords(inv).status}</span></div>
        </div>

        <div className="inv-parties inv-reveal" style={delay(1.3)}>
          <div>
            <span className="inv-lab">Billed to</span>
            <p><strong>{inv.customer.name}</strong><br />{phone}<br /><span style={{ whiteSpace: "pre-line" }}>{inv.customer.address}</span><br />{inv.customer.area}, {inv.customer.district}</p>
          </div>
          <div>
            <span className="inv-lab">Ship to</span>
            <p><strong>Same as billing</strong><br />{inv.customer.addressType === "office" ? "Office address" : "Home address"}<br />Delivery area: {zoneLabel(inv.zone)}</p>
          </div>
          <div>
            <span className="inv-lab">Sold by</span>
            <p>
              <strong>{inv.seller.name}{inv.seller.moreSellers > 0 && ` + ${inv.seller.moreSellers} more`}</strong><br />
              {inv.seller.kyc ? "KYC-verified seller" : "Seller"} · ID {inv.seller.sellerId}<br />
              {inv.seller.area}<br />
              Courier: {inv.seller.courier || "after packing"} · {inv.seller.parcels} parcel{inv.seller.parcels === 1 ? "" : "s"}
            </p>
          </div>
        </div>

        <table className="inv-table inv-reveal" style={delay(1.45)}>
          <thead>
            <tr>
              <th className="num">#</th><th>Description</th><th className="r">Qty</th>
              <th className="r inv-hide-m">Unit price</th><th className="r inv-hide-m">Discount</th><th className="r">Amount</th>
            </tr>
          </thead>
          <tbody>
            {inv.items.map((it, i) => (
              <tr key={it.sku + i}>
                <td className="num">{String(i + 1).padStart(2, "0")}</td>
                <td><b>{it.title}</b><small>SKU {it.sku} · Variant: {it.variant} · {it.returnDays}-day return</small></td>
                <td className="r">{it.qty}</td>
                <td className="r inv-hide-m"><Tk n={it.unitPrice} /></td>
                <td className="r inv-hide-m">{it.discount > 0 ? <Tk n={-it.discount} /> : "—"}</td>
                <td className="r"><b><Tk n={it.amount} /></b></td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="inv-sum inv-reveal" style={delay(1.6)}>
          <div>
            <div className="inv-pay">
              <span className="inv-lab">Payment</span>
              <div className="inv-row2">Method<b>{inv.paymentMethod}</b></div>
              <div className="inv-row2">{paymentWords(inv).amountLine}<b><Tk n={inv.total} /></b></div>
              {inv.paymentReference && <div className="inv-row2">Reference<b>{inv.paymentReference}</b></div>}
              <div className="inv-row2">Est. delivery<b>{inv.estDelivery}</b></div>
            </div>
            <div className="inv-words">Amount in words: <b>{amountInWords(inv.total)}</b></div>
          </div>
          <div className="inv-tot">
            <div className="inv-row2">Subtotal<b><Tk n={inv.subtotal} /></b></div>
            {inv.discount > 0 && <div className="inv-row2">Discount<b style={{ color: "#16a34a" }}><Tk n={-inv.discount} /></b></div>}
            <div className="inv-row2">Delivery · {zoneLabel(inv.zone)}<b><Tk n={inv.delivery} /></b></div>
            <div className="inv-grand"><span>{inv.status === "paid" ? "Total paid" : "Total due"}</span><b data-grand><Tk n={shown} /></b></div>
            {vat !== null && <div className="inv-row2">Includes VAT ({vatPercent(vat)}%)<b><Tk n={vatIncluded(inv.total, vat)} /></b></div>}
          </div>
        </div>

        <div className="inv-terms inv-reveal" style={delay(1.75)}>
          <div>
            <span className="inv-lab">Terms &amp; notes</span>
            <ol>
              <li>{paymentWords(inv).term}</li>
              <li>Returns accepted within 7 days of delivery in original condition. Refunds within 10 days of approval.</li>
              <li>Keep this invoice for warranty and return requests.</li>
              {inv.prescription && <li>Prescription: uploaded, and checked by a pharmacist before shipping.</li>}
            </ol>
          </div>
          <div className="inv-sign">
            <div className={`inv-sig ${signatureFont.className}`}>{company.name}</div>
            <div className="inv-line">Authorised by {company.legal_name || company.name}</div>
          </div>
        </div>
      </div>

      {!cancelled && (
        <div className={`inv-stamp${inv.status === "paid" ? " inv-stamp-paid" : ""}`} aria-hidden="true">
          {inv.status === "paid" ? (
            <>PAID<small>THANK YOU</small></>
          ) : inv.online ? (
            <>AWAITING<br />PAYMENT<small><span className="taka">৳</span>{fmtNum(inv.total).replace(/\.00$/, "")}</small></>
          ) : (
            <>DUE ON<br />DELIVERY<small>COD · <span className="taka">৳</span>{fmtNum(inv.total).replace(/\.00$/, "")}</small></>
          )}
        </div>
      )}

      <div className="inv-foot inv-reveal" style={delay(1.9)}>
        <div>
          <Barcode value={inv.orderNo} />
          <div className="inv-bc">{inv.orderNo}</div>
        </div>
        <div style={{ textAlign: "center" }}>
          This is a computer-generated invoice and needs no signature.<br />{company.website}
        </div>
        <div>Page 1 of 1</div>
      </div>
    </div>
  );
}
