import { afterEach, describe, expect, it, vi } from "vitest";

const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });

describe("real locations API", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    vi.resetModules();
  });

  it("maps districts and upazilas into the District shape the UI uses, Dhaka first", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "http://api.test");
    const calls: string[] = [];
    vi.stubGlobal("fetch", async (input: Request) => {
      const url = new URL(input.url);
      calls.push(`${url.pathname}${url.search}`);
      expect(input.credentials).toBe("include");
      if (url.pathname.endsWith("/areas")) {
        return json({
          items: [
            { id: "a1", upazila_id: "x", name: "Uttara", slug: "uttara", is_inside_dhaka: true, sort_order: 0 },
            { id: "a2", upazila_id: "y", name: "Dhanmondi", slug: "dhanmondi", is_inside_dhaka: true, sort_order: 1 },
          ],
          next_cursor: null,
        });
      }
      if (url.pathname.endsWith("/districts")) {
        return json({
          items: [
            { id: "d1", division_id: "v1", name_en: "Cumilla", name_bn: "x", is_inside_dhaka: false },
            { id: "d2", division_id: "v2", name_en: "Dhaka", name_bn: "x", is_inside_dhaka: false },
          ],
          next_cursor: null,
        });
      }
      const district = url.searchParams.get("district_id");
      return json({
        items: [{ id: "u", district_id: district, name_en: district === "d2" ? "Savar" : "Debidwar", name_bn: "x", is_inside_dhaka: false }],
        next_cursor: null,
      });
    });
    const { getDistricts } = await import("@/lib/api");
    const list = await getDistricts();
    expect(list.map((d) => d.name)).toEqual(["Dhaka", "Cumilla"]);
    expect(list[0]).toEqual({ name: "Dhaka", isDhakaCity: true, areas: ["Uttara", "Dhanmondi"], id: "d2", divisionId: "v2", upazilaIds: { Uttara: "x", Dhanmondi: "y" } });
    expect(list[1]).toEqual({ name: "Cumilla", isDhakaCity: false, areas: ["Debidwar"], id: "d1", divisionId: "v1", upazilaIds: { Debidwar: "u" } });
    expect(calls).toContain("/api/v1/locations/upazilas?district_id=d1");
    expect(calls).not.toContain("/api/v1/locations/upazilas?district_id=d2");
  });

  it("is on by default in development and falls back to the mock list when the backend is down", async () => {
    vi.stubEnv("NODE_ENV", "development");
    vi.stubEnv("NEXT_PUBLIC_API_URL", undefined as unknown as string);
    delete process.env.NEXT_PUBLIC_API_URL;
    const urls: string[] = [];
    vi.stubGlobal("fetch", async (input: Request) => {
      urls.push(input.url);
      throw new TypeError("connection refused");
    });
    vi.spyOn(console, "warn").mockImplementation(() => {});
    const { getDistricts } = await import("@/lib/api");
    const list = await getDistricts();
    expect(urls[0]).toMatch(/^http:\/\/localhost:8010\/api\/v1\/locations\//);
    expect(list).toHaveLength(64);
  });

  it("uses the mock districts when the API URL is set to empty", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_URL", "");
    const { getDistricts } = await import("@/lib/api");
    const list = await getDistricts();
    expect(list).toHaveLength(64);
    expect(list[0]?.areas).toContain("Dhanmondi");
  });
});
