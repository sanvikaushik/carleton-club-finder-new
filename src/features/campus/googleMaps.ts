import { importLibrary, setOptions } from "@googlemaps/js-api-loader";

export function getGoogleMapsApiKey(): string {
  return (import.meta.env.VITE_GOOGLE_MAPS_API_KEY as string | undefined)?.trim() ?? "";
}

let mapsPromise: Promise<typeof google.maps> | null = null;

/** Loads the Maps JS API (Map + Street View) once. */
export async function loadGoogleMaps(): Promise<typeof google.maps> {
  const key = getGoogleMapsApiKey();
  if (!key) {
    throw new Error("Missing VITE_GOOGLE_MAPS_API_KEY");
  }

  if (!mapsPromise) {
    setOptions({ key, v: "weekly" });
    mapsPromise = importLibrary("maps").then(() => google.maps);
  }

  return mapsPromise;
}

export function findNearestStreetView(
  maps: typeof google.maps,
  location: google.maps.LatLngLiteral,
  radiusMeters = 120,
): Promise<google.maps.StreetViewPanoramaData | null> {
  const service = new maps.StreetViewService();
  return new Promise((resolve) => {
    service.getPanorama(
      {
        location,
        radius: radiusMeters,
        preference: maps.StreetViewPreference.NEAREST,
        source: maps.StreetViewSource.OUTDOOR,
      },
      (data, status) => {
        if (status === maps.StreetViewStatus.OK && data) resolve(data);
        else resolve(null);
      },
    );
  });
}
