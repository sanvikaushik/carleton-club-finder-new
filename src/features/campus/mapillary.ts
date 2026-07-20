/** Fetch the nearest Mapillary image id around a lat/lng (Graph API). */

export type MapillaryImageHit = {
  id: string;
  lat?: number;
  lng?: number;
};

export function getMapillaryAccessToken(): string {
  return (import.meta.env.VITE_MAPILLARY_ACCESS_TOKEN as string | undefined)?.trim() ?? "";
}

export async function findNearestMapillaryImage(
  lat: number,
  lng: number,
  radiusMeters = 80,
): Promise<MapillaryImageHit | null> {
  const token = getMapillaryAccessToken();
  if (!token) return null;

  // Approximate bbox around the point (~1 deg lat ≈ 111km).
  const dLat = radiusMeters / 111_320;
  const dLng = radiusMeters / (111_320 * Math.cos((lat * Math.PI) / 180));
  const bbox = [lng - dLng, lat - dLat, lng + dLng, lat + dLat].join(",");

  const url = new URL("https://graph.mapillary.com/images");
  url.searchParams.set("access_token", token);
  url.searchParams.set("fields", "id,computed_geometry");
  url.searchParams.set("bbox", bbox);
  url.searchParams.set("limit", "20");

  const response = await fetch(url.toString());
  if (!response.ok) {
    throw new Error(`Mapillary lookup failed (${response.status})`);
  }

  const payload = (await response.json()) as {
    data?: Array<{ id: string; computed_geometry?: { coordinates?: [number, number] } }>;
  };

  const images = payload.data ?? [];
  if (!images.length) return null;

  let best: MapillaryImageHit | null = null;
  let bestDist = Number.POSITIVE_INFINITY;
  for (const image of images) {
    const coords = image.computed_geometry?.coordinates;
    if (!coords) {
      if (!best) best = { id: image.id };
      continue;
    }
    const [imageLng, imageLat] = coords;
    const dist = (imageLat - lat) ** 2 + (imageLng - lng) ** 2;
    if (dist < bestDist) {
      bestDist = dist;
      best = { id: image.id, lat: imageLat, lng: imageLng };
    }
  }

  return best;
}
