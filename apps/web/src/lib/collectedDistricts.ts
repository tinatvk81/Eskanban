const PAGE_SIZE = 100;

export async function fetchAllCollectedDistricts(
  cityId: number,
  signal?: AbortSignal,
): Promise<string[]> {
  const districts: string[] = [];
  const seen = new Set<string>();
  let offset = 0;

  while (true) {
    const params = new URLSearchParams({
      city_id: String(cityId),
      limit: String(PAGE_SIZE),
      offset: String(offset),
    });

    const response = await fetch(
      `/api/listings/collected/districts?${params.toString()}`,
      {
        method: "GET",
        cache: "no-store",
        ...(signal ? { signal } : {}),
      },
    );

    if (!response.ok) {
      throw new Error("districts_load_failed");
    }

    const payload: unknown = await response.json();
    const page = Array.isArray(payload)
      ? payload.filter((item): item is string => typeof item === "string")
      : [];

    for (const district of page) {
      if (!seen.has(district)) {
        seen.add(district);
        districts.push(district);
      }
    }

    offset += page.length;

    if (page.length < PAGE_SIZE) {
      break;
    }
  }

  return districts;
}