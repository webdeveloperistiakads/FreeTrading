import { describe, expect, it } from "vitest";
import { emptySiteInfo, fillCompany, invoiceCompanyLines, telHref, vatIncluded, vatPercent, whatsappHref } from "@/lib/company";
import { contact, help, privacy, terms } from "@/lib/content/footer-pages";

const empty = emptySiteInfo("example.test");
const set = { ...empty, address: "Road 1, Dhaka", hotline: "09600-000000", support_email: "help@example.test", privacy_email: "privacy@example.test", dbid: "123" };

describe("company details", () => {
  it("fills tokens and drops whatever needs an empty value", () => {
    const filled = JSON.stringify([fillCompany(terms, set), fillCompany(privacy, set), fillCompany(help, set), fillCompany(contact, set)]);
    expect(filled).not.toMatch(/\{COMPANY_|\[[A-Z ]{4,}\]/);
    expect(filled).toContain("DBID: 123");
    expect(filled).toContain("tel:09600-000000");
    expect(filled).not.toContain("WhatsApp\",\"text");
    const bare = JSON.stringify([fillCompany(terms, empty), fillCompany(privacy, empty), fillCompany(help, empty)]);
    expect(bare).not.toMatch(/\{COMPANY_|DBID|Email us at|tel:/);
    expect(bare).toContain("Start a chat");
    expect(fillCompany("Call {COMPANY_HOTLINE}.", empty)).toBe("");
  });

  it("keeps functions of the page content", () => {
    expect(typeof fillCompany(contact, set).form.success).toBe("function");
  });

  it("computes the VAT inside a price, half up", () => {
    expect(vatIncluded(115, 1500)).toBe(15);
    expect(vatIncluded(1290, 1500)).toBe(168.26);
    expect(vatIncluded(1, 750)).toBe(0.07);
    expect(vatIncluded(0.23, 1500)).toBe(0.03);
    expect([vatPercent(1500), vatPercent(750)]).toEqual(["15", "7.5"]);
  });

  it("builds the invoice lines and links", () => {
    expect(invoiceCompanyLines(empty, true)).toEqual([]);
    expect(invoiceCompanyLines({ ...set, bin: "9" }, true)).toEqual(["Road 1, Dhaka", "BIN 9 · DBID 123", "help@example.test · 09600-000000"]);
    expect(invoiceCompanyLines({ ...set, bin: "9" }, false)[1]).toBe("DBID 123");
    expect(telHref("+880 1700-000000")).toBe("tel:+8801700000000");
    expect(whatsappHref("01700-000000")).toBe("https://wa.me/8801700000000");
  });
});
