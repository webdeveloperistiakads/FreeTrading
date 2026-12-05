/** Real locations from the backend (GET /api/v1/locations/*). Used when NEXT_PUBLIC_API_URL is set. */
import type { District } from "@/types";
import { api, toApiError } from "./client";

let cache: Promise<District[]> | null = null;

async function load(): Promise<District[]> {
  const districts = await api.GET("/api/v1/locations/districts");
  if (districts.error || !districts.data) throw toApiError(districts.error, districts.response.status);

  // Dhaka offers its neighbourhoods (Uttara, Mirpur ...) from /locations/areas, like the mock list.
  const dhakaAreas = await api.GET("/api/v1/locations/areas");
  const neighbourhoods = dhakaAreas.data?.items.map((a) => a.name) ?? [];
  const neighbourhoodIds = Object.fromEntries((dhakaAreas.data?.items ?? []).map((a) => [a.name, a.upazila_id]));

  const withAreas = await Promise.all(
    districts.data.items.map(async (d) => {
      const isDhaka = d.name_en === "Dhaka";
      let areas = isDhaka ? neighbourhoods : [];
      let upazilaIds: Record<string, string> = isDhaka ? neighbourhoodIds : {};
      if (areas.length === 0) {
        const res = await api.GET("/api/v1/locations/upazilas", { params: { query: { district_id: d.id } } });
        if (res.error || !res.data) throw toApiError(res.error, res.response.status);
        areas = res.data.items.map((u) => u.name_en);
        upazilaIds = Object.fromEntries(res.data.items.map((u) => [u.name_en, u.id]));
      }
      return { name: d.name_en, isDhakaCity: d.is_inside_dhaka || isDhaka, areas, id: d.id, divisionId: d.division_id, upazilaIds } satisfies District;
    }),
  );
  // Dhaka first, like the mock list, then A to Z.
  return withAreas.sort((a, b) => Number(b.name === "Dhaka") - Number(a.name === "Dhaka") || a.name.localeCompare(b.name));
}

/** All districts with their upazilas as `areas`. Fetched once per page load (the API caches for 24 hours). */
export function fetchDistricts(): Promise<District[]> {
  cache ??= load().catch((error) => {
    cache = null;
    throw error;
  });
  return cache;
}
