import { describe, expect, it } from "vitest";
import { discountPercent, formatDate, formatDateTime, formatMoney } from "../src/lib/format";

describe("formatMoney", () => {
  it("uses South-Asian grouping", () => {
    expect(formatMoney(1290)).toBe("৳1,290");
    expect(formatMoney(482350)).toBe("৳4,82,350");
    expect(formatMoney(60)).toBe("৳60");
    expect(formatMoney(12345678)).toBe("৳1,23,45,678");
  });
});

describe("dates (Asia/Dhaka)", () => {
  it("formats date and date-time", () => {
    expect(formatDate("2026-11-09T04:12:00Z")).toBe("9 Nov 2026");
    expect(formatDateTime("2026-11-09T04:12:00Z")).toBe("9 Nov, 10:12");
  });
  it("rolls over the day in Dhaka time", () => {
    expect(formatDate("2026-11-08T19:00:00Z")).toBe("9 Nov 2026");
  });
});

describe("discountPercent", () => {
  it("rounds and handles no old price", () => {
    expect(discountPercent(1290, 2150)).toBe(40);
    expect(discountPercent(100)).toBe(0);
  });
});
