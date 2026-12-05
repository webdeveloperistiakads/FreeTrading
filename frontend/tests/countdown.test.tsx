import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { FlashCountdown } from "@/components/countdown/FlashCountdown";
import { RibbonDigit } from "@/components/countdown/RibbonDigit";
import { FlashBarText, FlashLivePill } from "@/components/countdown/FlashStatus";

describe("Ribbon Slice countdown (server render = first client render)", () => {
  it("shows a placeholder, no slices and a timer role before it starts", () => {
    const html = renderToString(<FlashCountdown endsAt={Date.now() + 3_600_000} size="lg" surface="onBrand" labels />);
    expect(html).toContain('role="timer"');
    expect(html).toContain('aria-live="off"');
    expect(html.match(/--/g)).toHaveLength(3); // hours, minutes, seconds
    expect(html).not.toMatch(/slice/i);
    expect(html).toContain("Hours");
    expect(html).toContain("Seconds");
  });

  it("a resting digit slot is one hidden span, no layers", () => {
    const html = renderToString(<RibbonDigit value="7" />);
    expect(html).toContain('aria-hidden="true"');
    expect(html).toContain(">7<");
    expect(html.match(/<span/g)).toHaveLength(2); // the slot and the digit, nothing else
  });

  it("the Live pill and bar text render the live state first", () => {
    expect(renderToString(<FlashLivePill endsAt={Date.now() + 5000} />)).toContain("Live");
    expect(renderToString(<FlashBarText endsAt={Date.now() + 5000} upToPercent={40} />)).toContain("Up to 40% off");
  });
});
