import { describe, expect, it } from "vitest";
import { amountInWords } from "../src/lib/invoice/amountInWords";

describe("amountInWords", () => {
  it("writes taka amounts", () => {
    expect(amountInWords(1210)).toBe("One thousand two hundred ten taka only.");
    expect(amountInWords(1270)).toBe("One thousand two hundred seventy taka only.");
    expect(amountInWords(60)).toBe("Sixty taka only.");
    expect(amountInWords(21)).toBe("Twenty-one taka only.");
    expect(amountInWords(0)).toBe("Zero taka only.");
  });
  it("uses lakh and crore", () => {
    expect(amountInWords(100000)).toBe("One lakh taka only.");
    expect(amountInWords(482350)).toBe("Four lakh eighty-two thousand three hundred fifty taka only.");
    expect(amountInWords(12500000)).toBe("One crore twenty-five lakh taka only.");
  });
  it("adds paisa", () => {
    expect(amountInWords(1210.5)).toBe("One thousand two hundred ten taka and fifty paisa only.");
  });
});
