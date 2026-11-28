import { describe, expect, it } from "vitest";
import { cleanEvent, sentryOptions } from "@/lib/sentry-options";

describe("error reports", () => {
  it("leave without anything a person sent", () => {
    const sent = JSON.stringify(
      cleanEvent({
        request: { url: "https://shop.test/track?phone=01712345678", cookies: { a: "token" }, data: { otp: "482913" }, headers: {} },
        user: { ip_address: "203.0.113.9" },
        extra: { code: "482913" },
        breadcrumbs: [{ message: "typed 482913" }],
        exception: { values: [{ value: "could not text +8801712345678" }] },
      }),
    );
    for (const secret of ["1712345678", "482913", "token", "203.0.113.9"]) expect(sent).not.toContain(secret);
    expect(sent).toContain("https://shop.test/track");
  });

  it("send no personal data by default and no traces", () => {
    expect(sentryOptions("https://k@sentry.invalid/1")).toMatchObject({ sendDefaultPii: false, tracesSampleRate: 0, maxBreadcrumbs: 0 });
  });
});
