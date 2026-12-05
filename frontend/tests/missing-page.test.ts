import { describe, expect, it } from "vitest";
import Missing, { dynamic } from "@/app/[...missing]/page";

describe("an address that no page answers", () => {
  it("is never kept for the next visitor (scripts/check-admin-leak.mjs proves it on a built site)", () => {
    expect(dynamic).toBe("force-dynamic");
    expect(() => Missing()).toThrow(/NEXT_HTTP_ERROR_FALLBACK;404|NEXT_NOT_FOUND/);
  });
});
