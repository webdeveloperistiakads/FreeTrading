/* Vector PDF of an invoice (A4, portrait). Loaded lazily by lib/invoice/download.ts, never in the page bundle. */
import { Circle, Document, Ellipse, Font, Page, Path, Rect, StyleSheet, Svg, Text, View } from "@react-pdf/renderer";
import { invoiceCompanyLines, vatIncluded, vatPercent, type SiteInfo } from "@/lib/company";
import { amountInWords } from "@/lib/invoice/amountInWords";
import { code128 } from "@/lib/invoice/barcode";
import { fmtNum, formatPhone, invoiceDateLabel, paymentWords, zoneLabel, type InvoiceDocument } from "@/lib/invoice/model";

const origin = typeof window === "undefined" ? "" : window.location.origin;
Font.register({
  family: "Jakarta",
  fonts: [
    { src: `${origin}/fonts/plus-jakarta-sans-400.woff`, fontWeight: 400 },
    { src: `${origin}/fonts/plus-jakarta-sans-700.woff`, fontWeight: 700 },
    { src: `${origin}/fonts/plus-jakarta-sans-800.woff`, fontWeight: 800 },
  ],
});
// Plus Jakarta Sans has no ৳ glyph: Noto Sans Bengali supplies it (the same trick the website uses).
Font.register({
  family: "NotoBn",
  fonts: [
    { src: `${origin}/fonts/noto-sans-bengali-400.woff`, fontWeight: 400 },
    { src: `${origin}/fonts/noto-sans-bengali-700.woff`, fontWeight: 700 },
  ],
});
Font.register({ family: "Signature", src: `${origin}/fonts/mrs-saint-delafield-400.woff` });
Font.registerHyphenationCallback((word) => [word]);

const INK = "#15181D";
const MUTED = "#6B7280";
const LINE = "#E6E7EA";

const s = StyleSheet.create({
  page: { fontFamily: "Jakarta", fontSize: 8.6, color: "#1F2329", lineHeight: 1.45, paddingBottom: 46 },
  band: { height: 4, flexDirection: "row" },
  in: { paddingHorizontal: 34, paddingTop: 28 },
  row: { flexDirection: "row" },
  between: { flexDirection: "row", justifyContent: "space-between" },
  name: { fontSize: 15, fontWeight: 800, color: INK },
  legal: { color: MUTED, fontSize: 7.6, lineHeight: 1.6, marginTop: 8 },
  h3: { fontSize: 19, fontWeight: 800, letterSpacing: 3.4, color: INK, textAlign: "right", lineHeight: 1 },
  copy: { fontSize: 6.8, letterSpacing: 1.4, color: "#9CA3AF", textAlign: "right", marginTop: 7 },
  meta: { flexDirection: "row", marginTop: 18, borderWidth: 1, borderColor: LINE, borderRadius: 7, overflow: "hidden" },
  metaCell: { flex: 1, paddingVertical: 8, paddingHorizontal: 10, backgroundColor: "#FAFAFB", borderRightWidth: 1, borderRightColor: LINE },
  lab: { fontSize: 6.4, letterSpacing: 1.1, color: "#9CA3AF", fontWeight: 700, marginBottom: 3 },
  bold: { fontWeight: 700, color: INK },
  parties: { flexDirection: "row", marginTop: 16, marginBottom: 16 },
  party: { flex: 1, paddingRight: 14 },
  partyText: { color: "#4B5563" },
  th: { backgroundColor: INK, flexDirection: "row", borderRadius: 6, paddingVertical: 7, paddingHorizontal: 8 },
  thText: { color: "#fff", fontSize: 6.4, letterSpacing: 1.1, fontWeight: 700 },
  tr: { flexDirection: "row", paddingVertical: 9, paddingHorizontal: 8, borderBottomWidth: 1, borderBottomColor: "#EEF0F2" },
  small: { color: MUTED, fontSize: 7.2, marginTop: 2 },
  sum: { flexDirection: "row", marginTop: 14 },
  pay: { borderWidth: 1, borderColor: LINE, borderRadius: 7, padding: 10, backgroundColor: "#FAFAFB" },
  kv: { flexDirection: "row", justifyContent: "space-between", marginVertical: 3, color: "#4B5563" },
  grand: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-end", marginTop: 6, paddingTop: 9, paddingBottom: 2, borderTopWidth: 1.6, borderTopColor: INK },
  terms: { flexDirection: "row", marginTop: 20, paddingTop: 14, borderTopWidth: 1, borderTopColor: "#EEF0F2" },
  foot: { position: "absolute", left: 0, right: 0, bottom: 0, height: 56, flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 34, backgroundColor: "#F6F7F8", borderTopWidth: 1, borderTopColor: "#EEF0F2", fontSize: 7, color: MUTED },
});

/** The Freya mark drawn as vector paths (same values as public/brand/freya-logo-mark.svg), so it stays sharp in the PDF. */
function PdfLogoMark({ size }: { size: number }) {
  return (
    <Svg viewBox="0 0 100 100" width={size} height={size} style={{ marginRight: 9 }}>
      <Circle cx={50} cy={50} r={47} fill="#3A3D42" />
      <Ellipse cx={50} cy={50} rx={47} ry={39} transform="rotate(-25 50 50)" fill="#F86B1B" />
      <Path d="M21 40 A31 31 0 0 1 70 23" fill="none" stroke="#fff" strokeWidth={3.4} strokeLinecap="round" />
      <Path d="M79 61 A31 31 0 0 1 49 82" fill="none" stroke="#fff" strokeWidth={3.4} strokeLinecap="round" />
      <Path d="M35 72 V45 Q35 33 47 33 H66 L63 41 H48 Q44 41 44 45 V68 Z" fill="#fff" />
      <Path d="M47 47 H66 L63 54 H58 V76 L50 72 V54 H47 Z" fill="#fff" />
    </Svg>
  );
}

/** ৳ in the Bengali font, the number in Jakarta. */
function Tk({ n, bold, color, size }: { n: number; bold?: boolean; color?: string; size?: number }) {
  const w = bold ? 700 : 400;
  return (
    <Text style={{ fontWeight: w, color, fontSize: size }}>
      {n < 0 ? "−" : ""}
      <Text style={{ fontFamily: "NotoBn", fontWeight: w }}>৳</Text>
      {fmtNum(n)}
    </Text>
  );
}

function PdfBarcode({ value, width = 120, height = 24 }: { value: string; width?: number; height?: number }) {
  const { bars, modules } = code128(value);
  const unit = width / modules;
  return (
    <Svg width={width} height={height}>
      {bars.map(([x, w]) => (
        <Rect key={x} x={x * unit} y={0} width={w * unit} height={height} fill={INK} />
      ))}
    </Svg>
  );
}

export function InvoicePdf({ invoice: inv, company }: { invoice: InvoiceDocument; company: SiteInfo }) {
  const vat = inv.vatRateBps ?? null;
  const [firstWord, ...otherWords] = company.name.split(" ");
  const phone = formatPhone(inv.customer.phone);
  const stampColor = inv.status === "paid" ? "#16A34A" : "#D97706";
  const statusColor = inv.status === "paid" ? "#15803D" : inv.status === "cancelled" ? MUTED : "#B45309";
  const col = { no: 22, qty: 30, unit: 62, disc: 58, amt: 68 };
  return (
    <Document title={`Invoice ${inv.invoiceNo}`} author={company.legal_name || company.name} subject={`Order ${inv.orderNo}`}>
      <Page size="A4" style={s.page}>
        <View style={s.band}>
          <View style={{ width: "70%", backgroundColor: INK }} />
          <View style={{ width: "30%", backgroundColor: "#F86B1B" }} />
        </View>
        <View style={s.in}>
          <View style={s.between}>
            <View>
              <View style={{ flexDirection: "row", alignItems: "center" }}>
                <PdfLogoMark size={34} />
                <Text style={s.name}><Text style={{ color: "#F86B1B" }}>{firstWord}</Text> {otherWords.join(" ")}</Text>
              </View>
              <Text style={s.legal}>
                {invoiceCompanyLines(company, vat !== null).join("\n")}
              </Text>
            </View>
            <View>
              <Text style={s.h3}>INVOICE</Text>
              <Text style={s.copy}>ORIGINAL · CUSTOMER COPY</Text>
            </View>
          </View>

          <View style={s.meta}>
            <View style={s.metaCell}><Text style={s.lab}>INVOICE NO.</Text><Text style={s.bold}>{inv.invoiceNo}</Text></View>
            <View style={s.metaCell}><Text style={s.lab}>INVOICE DATE</Text><Text style={s.bold}>{invoiceDateLabel(inv.issuedAt)}</Text></View>
            <View style={s.metaCell}><Text style={s.lab}>ORDER NO.</Text><Text style={s.bold}>{inv.orderNo}</Text></View>
            <View style={[s.metaCell, { borderRightWidth: 0 }]}><Text style={s.lab}>PAYMENT STATUS</Text><Text style={{ fontWeight: 700, color: statusColor }}>{paymentWords(inv).status}</Text></View>
          </View>

          <View style={s.parties}>
            <View style={s.party}>
              <Text style={s.lab}>BILLED TO</Text>
              <Text style={s.partyText}><Text style={s.bold}>{inv.customer.name}</Text>{"\n"}{phone}{"\n"}{inv.customer.address}{"\n"}{inv.customer.area}, {inv.customer.district}</Text>
            </View>
            <View style={s.party}>
              <Text style={s.lab}>SHIP TO</Text>
              <Text style={s.partyText}><Text style={s.bold}>Same as billing</Text>{"\n"}{inv.customer.addressType === "office" ? "Office address" : "Home address"}{"\n"}Delivery area: {zoneLabel(inv.zone)}</Text>
            </View>
            <View style={s.party}>
              <Text style={s.lab}>SOLD BY</Text>
              <Text style={s.partyText}>
                <Text style={s.bold}>{inv.seller.name}{inv.seller.moreSellers > 0 ? ` + ${inv.seller.moreSellers} more` : ""}</Text>{"\n"}
                {inv.seller.kyc ? "KYC-verified seller" : "Seller"} · ID {inv.seller.sellerId}{"\n"}{inv.seller.area}{"\n"}Courier: {inv.seller.courier} · {inv.seller.parcels} parcel{inv.seller.parcels === 1 ? "" : "s"}
              </Text>
            </View>
          </View>

          <View style={s.th}>
            <Text style={[s.thText, { width: col.no }]}>#</Text>
            <Text style={[s.thText, { flex: 1 }]}>DESCRIPTION</Text>
            <Text style={[s.thText, { width: col.qty, textAlign: "right" }]}>QTY</Text>
            <Text style={[s.thText, { width: col.unit, textAlign: "right" }]}>UNIT PRICE</Text>
            <Text style={[s.thText, { width: col.disc, textAlign: "right" }]}>DISCOUNT</Text>
            <Text style={[s.thText, { width: col.amt, textAlign: "right" }]}>AMOUNT</Text>
          </View>
          {inv.items.map((it, i) => (
            <View key={it.sku + i} style={s.tr} wrap={false}>
              <Text style={{ width: col.no, color: "#9CA3AF" }}>{String(i + 1).padStart(2, "0")}</Text>
              <View style={{ flex: 1, paddingRight: 8 }}>
                <Text style={s.bold}>{it.title}</Text>
                <Text style={s.small}>SKU {it.sku} · Variant: {it.variant} · {it.returnDays}-day return</Text>
              </View>
              <Text style={{ width: col.qty, textAlign: "right" }}>{it.qty}</Text>
              <View style={{ width: col.unit, alignItems: "flex-end" }}><Tk n={it.unitPrice} /></View>
              <View style={{ width: col.disc, alignItems: "flex-end" }}>{it.discount > 0 ? <Tk n={-it.discount} /> : <Text>—</Text>}</View>
              <View style={{ width: col.amt, alignItems: "flex-end" }}><Tk n={it.amount} bold /></View>
            </View>
          ))}

          <View style={s.sum} wrap={false}>
            <View style={{ flex: 1, paddingRight: 24 }}>
              <View style={s.pay}>
                <Text style={s.lab}>PAYMENT</Text>
                <View style={s.kv}><Text>Method</Text><Text style={s.bold}>{inv.paymentMethod}</Text></View>
                <View style={s.kv}><Text>{paymentWords(inv).amountLine}</Text><Tk n={inv.total} bold color={INK} /></View>
                {inv.paymentReference ? <View style={s.kv}><Text>Reference</Text><Text style={s.bold}>{inv.paymentReference}</Text></View> : null}
                <View style={s.kv}><Text>Est. delivery</Text><Text style={s.bold}>{inv.estDelivery}</Text></View>
              </View>
              <Text style={{ marginTop: 9, fontSize: 8, color: "#4B5563" }}>Amount in words: <Text style={s.bold}>{amountInWords(inv.total)}</Text></Text>
            </View>
            <View style={{ width: 215 }}>
              <View style={s.kv}><Text>Subtotal</Text><Tk n={inv.subtotal} color={INK} /></View>
              {inv.discount > 0 && <View style={s.kv}><Text>Discount</Text><Tk n={-inv.discount} color="#16A34A" /></View>}
              <View style={s.kv}><Text>Delivery · {zoneLabel(inv.zone)}</Text><Tk n={inv.delivery} color={INK} /></View>
              <View style={s.grand}>
                <Text style={{ fontSize: 7.6, letterSpacing: 1.1, fontWeight: 800, color: INK }}>{inv.status === "paid" ? "TOTAL PAID" : "TOTAL DUE"}</Text>
                <Tk n={inv.total} bold color={INK} size={18} />
              </View>
              {vat !== null && <View style={[s.kv, { marginTop: 9 }]}><Text>Includes VAT ({vatPercent(vat)}%)</Text><Tk n={vatIncluded(inv.total, vat)} color={INK} /></View>}
            </View>
          </View>

          <View style={s.terms} wrap={false}>
            <View style={{ flex: 1, paddingRight: 24 }}>
              <Text style={s.lab}>TERMS &amp; NOTES</Text>
              <Text style={{ color: "#4B5563", fontSize: 7.8, lineHeight: 1.65 }}>
                1. {paymentWords(inv).term}{"\n"}
                2. Returns accepted within 7 days of delivery in original condition. Refunds within 10 days of approval.{"\n"}
                3. Keep this invoice for warranty and return requests.{inv.prescription ? "\n4. Prescription: uploaded, and checked by a pharmacist before shipping." : ""}
              </Text>
            </View>
            <View style={{ width: 160, alignItems: "center", justifyContent: "flex-end" }}>
              <View style={{ height: 46, justifyContent: "center", marginBottom: 6 }}><Text style={{ fontFamily: "Signature", fontSize: 30, lineHeight: 1, color: "#1B2A4A", transform: "rotate(-4deg)" }}>{company.name}</Text></View>
              <View style={{ borderTopWidth: 1, borderTopColor: INK, paddingTop: 4, width: "100%" }}>
                <Text style={{ textAlign: "center", fontSize: 7.4, color: "#4B5563" }}>Authorised by {company.legal_name || company.name}</Text>
              </View>
            </View>
          </View>
        </View>

        {inv.status !== "cancelled" && (
          <View style={{ position: "absolute", right: 168, top: 74, transform: "rotate(-12deg)", opacity: 0.85, borderWidth: 2, borderColor: stampColor, borderRadius: 6, paddingVertical: 4, paddingHorizontal: 9 }}>
            <Text style={{ color: stampColor, fontWeight: 800, fontSize: 9.5, letterSpacing: 1.8, textAlign: "center" }}>{inv.status === "paid" ? "PAID" : inv.online ? "AWAITING\nPAYMENT" : "DUE ON\nDELIVERY"}</Text>
            <Text style={{ color: stampColor, fontWeight: 700, fontSize: 6.6, letterSpacing: 1, textAlign: "center" }}>
              {inv.status === "paid" ? "THANK YOU" : inv.online ? "ONLINE" : <>COD · <Text style={{ fontFamily: "NotoBn" }}>৳</Text>{fmtNum(inv.total).replace(/\.00$/, "")}</>}
            </Text>
          </View>
        )}

        <View style={s.foot} fixed>
          <View style={{ alignItems: "center" }}>
            <PdfBarcode value={inv.orderNo} />
            <Text style={{ fontSize: 6.4, letterSpacing: 1.6, marginTop: 2 }}>{inv.orderNo}</Text>
          </View>
          <Text style={{ textAlign: "center" }}>This is a computer-generated invoice and needs no signature.{"\n"}{company.website}</Text>
          <Text render={({ pageNumber, totalPages }) => `Page ${pageNumber} of ${totalPages}`} />
        </View>
      </Page>
    </Document>
  );
}
