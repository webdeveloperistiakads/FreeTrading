import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import HomePage from "@/app/(store)/(home)/page";
import { HeroCarousel } from "@/components/home/hero-carousel";
import { DEFAULT_HERO, DEFAULT_HERO_PHOTO } from "@/config/default-hero";

vi.mock("@/lib/view-transitions", () => ({ Link: (props: React.ComponentProps<"a">) => <a {...props} /> }));

afterEach(() => vi.unstubAllGlobals());

const nothing = { hero_banners: [], categories: [], flash_sale: null, sections: [] };
const answers: [string, () => Response][] = [
  ["there are no banners", () => new Response(JSON.stringify(nothing), { headers: { "content-type": "application/json" } })],
  ["the backend fails", () => new Response("{}", { status: 500, headers: { "content-type": "application/json" } })],
];

describe("the home page hero", () => {
  it.each(answers)("shows the built-in banner when %s", async (_, answer) => {
    vi.stubGlobal("fetch", async (input: Request | string) => {
      const url = typeof input === "string" ? input : input.url;
      return url.includes("/api/v1/home") ? answer() : new Response("{}", { status: 404, headers: { "content-type": "application/json" } });
    });
    vi.spyOn(console, "warn").mockImplementation(() => {});
    const html = renderToString(await HomePage());
    expect(html).toContain('data-slide="0"');
    expect(html).toContain(DEFAULT_HERO.headline);
    expect(html).toContain("Shop now");
    expect(html).toContain("Sell on Freya");
    expect(html).toContain(encodeURIComponent(DEFAULT_HERO_PHOTO));
  });

  it("gives a banner without a picture the built-in photo", () => {
    const html = renderToString(<HeroCarousel banners={[{ ...DEFAULT_HERO, id: "b", headline: "A banner of ours", image: undefined }]} />);
    expect(html).toContain("A banner of ours");
    expect(html).toContain(encodeURIComponent(DEFAULT_HERO_PHOTO));
  });
});
