import React, { useEffect, useMemo, useRef, useState } from "react";
import { Building } from "../../api/client";
import {
  CARLETON_BOUNDS,
  CARLETON_CENTER,
  CARLETON_DEFAULT_ZOOM,
  CampusMapMarker,
  getCampusMapMarkers,
} from "./campusMapData";
import { findNearestStreetView, getGoogleMapsApiKey, loadGoogleMaps } from "./googleMaps";

type Props = {
  ariaLabel: string;
  buildings: Building[];
  countsByBuilding?: Map<string, number>;
  friendCountsByBuilding?: Map<string, number>;
  onSelectBuilding: (building: Building) => void;
  selectedBuildingId?: string | null;
};

type HoverInfo = {
  markerId: string;
  code: string;
  name: string;
  count: number;
  friendCount: number;
};

function escapeHtml(value: string) {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function distanceMeters(a: google.maps.LatLngLiteral, b: google.maps.LatLngLiteral) {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(b.lat - a.lat);
  const dLng = toRad(b.lng - a.lng);
  const lat1 = toRad(a.lat);
  const lat2 = toRad(b.lat);
  const h =
    Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLng / 2) ** 2;
  return 6371000 * 2 * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h));
}

function bearingDegrees(from: google.maps.LatLngLiteral, to: google.maps.LatLngLiteral) {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const φ1 = toRad(from.lat);
  const φ2 = toRad(to.lat);
  const Δλ = toRad(to.lng - from.lng);
  const y = Math.sin(Δλ) * Math.cos(φ2);
  const x = Math.cos(φ1) * Math.sin(φ2) - Math.sin(φ1) * Math.cos(φ2) * Math.cos(Δλ);
  return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
}

const STREET_LABEL_RADIUS_M = 240;

function makeStreetLabelIcon(maps: typeof google.maps, code: string, highlighted: boolean) {
  const fill = highlighted ? "#c8102e" : "#ffd60a";
  const text = highlighted ? "#ffffff" : "#0d121a";
  const label = code.slice(0, 4);
  const width = Math.max(46, 12 + label.length * 10);
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="34" viewBox="0 0 ${width} 34">
      <rect x="1" y="1" width="${width - 2}" height="24" rx="8" fill="${fill}" stroke="#0d121a" stroke-width="2"/>
      <text x="${width / 2}" y="17" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="800" fill="${text}">${label}</text>
      <path d="M${width / 2 - 6} 25 L${width / 2} 32 L${width / 2 + 6} 25 Z" fill="${fill}" stroke="#0d121a" stroke-width="1.5"/>
    </svg>
  `.trim();

  return {
    url: `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`,
    scaledSize: new maps.Size(width, 34),
    anchor: new maps.Point(width / 2, 34),
  };
}

export const CampusStreetMap: React.FC<Props> = ({
  ariaLabel,
  buildings,
  countsByBuilding,
  friendCountsByBuilding,
  onSelectBuilding,
  selectedBuildingId,
}) => {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const streetContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<google.maps.Map | null>(null);
  const panoramaRef = useRef<google.maps.StreetViewPanorama | null>(null);
  const markersRef = useRef<google.maps.Marker[]>([]);
  const streetMarkersRef = useRef<google.maps.Marker[]>([]);
  const streetInfoWindowRef = useRef<google.maps.InfoWindow | null>(null);
  const infoWindowRef = useRef<google.maps.InfoWindow | null>(null);
  const mapsApiRef = useRef<typeof google.maps | null>(null);
  const streetPositionListenerRef = useRef<google.maps.MapsEventListener | null>(null);

  const [apiReady, setApiReady] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [streetOpen, setStreetOpen] = useState(false);
  const [streetBusy, setStreetBusy] = useState(false);
  const [streetError, setStreetError] = useState<string | null>(null);
  const [streetLabel, setStreetLabel] = useState<string | null>(null);
  const [streetFacingName, setStreetFacingName] = useState<string | null>(null);
  const [hover, setHover] = useState<HoverInfo | null>(null);
  const [keyPresent] = useState(() => Boolean(getGoogleMapsApiKey()));

  const mapMarkers = useMemo(() => getCampusMapMarkers(buildings), [buildings]);
  const markersByBuildingId = useMemo(() => {
    const map = new Map<string, CampusMapMarker>();
    for (const marker of mapMarkers) {
      if (marker.building) map.set(marker.building.id, marker);
    }
    return map;
  }, [mapMarkers]);

  const countsRef = useRef({ countsByBuilding, friendCountsByBuilding });
  countsRef.current = { countsByBuilding, friendCountsByBuilding };

  const onSelectRef = useRef(onSelectBuilding);
  onSelectRef.current = onSelectBuilding;

  const mapMarkersStreetRef = useRef(mapMarkers);
  mapMarkersStreetRef.current = mapMarkers;

  const selectedBuildingIdStreetRef = useRef(selectedBuildingId);
  selectedBuildingIdStreetRef.current = selectedBuildingId;

  function clearStreetMarkers() {
    streetMarkersRef.current.forEach((marker) => marker.setMap(null));
    streetMarkersRef.current = [];
    streetInfoWindowRef.current?.close();
  }

  function syncStreetBuildingLabels() {
    const maps = mapsApiRef.current;
    const panorama = panoramaRef.current;
    if (!maps || !panorama || !streetOpen) return;

    const panoPos = panorama.getPosition();
    if (!panoPos) return;
    const origin = { lat: panoPos.lat(), lng: panoPos.lng() };

    clearStreetMarkers();
    if (!streetInfoWindowRef.current) {
      streetInfoWindowRef.current = new maps.InfoWindow();
    }

    const nearby = mapMarkersStreetRef.current
      .filter((campusMarker) => campusMarker.building)
      .map((campusMarker) => ({
        campusMarker,
        distance: distanceMeters(origin, { lat: campusMarker.lat, lng: campusMarker.lng }),
      }))
      .filter((item) => item.distance <= STREET_LABEL_RADIUS_M)
      .sort((a, b) => a.distance - b.distance)
      .slice(0, 18);

    for (const { campusMarker } of nearby) {
      const building = campusMarker.building!;
      const selected = building.id === selectedBuildingIdStreetRef.current;
      const count = countsRef.current.countsByBuilding?.get(building.id) ?? 0;
      const friendCount = countsRef.current.friendCountsByBuilding?.get(building.id) ?? 0;

      const marker = new maps.Marker({
        map: panorama,
        position: { lat: campusMarker.lat, lng: campusMarker.lng },
        title: campusMarker.name,
        zIndex: selected ? 2000 : 1000,
        icon: makeStreetLabelIcon(maps, campusMarker.code, selected),
        optimized: false,
      });

      marker.addListener("click", () => {
        streetInfoWindowRef.current?.setContent(
          `<div class="campusMapPopupInner">
            <div class="campusMapPopupTitle">${escapeHtml(campusMarker.name)}</div>
            <div class="campusMapPopupMeta">${escapeHtml(campusMarker.code)}${
              count > 0 ? ` · ${count} events` : ""
            }${friendCount > 0 ? ` · ${friendCount} friends` : ""}</div>
          </div>`,
        );
        streetInfoWindowRef.current?.open({ map: panorama, anchor: marker });
        onSelectRef.current(building);
      });

      streetMarkersRef.current.push(marker);
    }

    updateFacingBuildingName();
  }

  function updateFacingBuildingName() {
    const panorama = panoramaRef.current;
    if (!panorama) {
      setStreetFacingName(null);
      return;
    }
    const panoPos = panorama.getPosition();
    const pov = panorama.getPov();
    if (!panoPos || !pov) {
      setStreetFacingName(null);
      return;
    }

    const origin = { lat: panoPos.lat(), lng: panoPos.lng() };
    let best: { name: string; score: number } | null = null;

    for (const campusMarker of mapMarkersStreetRef.current) {
      if (!campusMarker.building) continue;
      const target = { lat: campusMarker.lat, lng: campusMarker.lng };
      const distance = distanceMeters(origin, target);
      if (distance < 12 || distance > STREET_LABEL_RADIUS_M) continue;

      const headingToBuilding = bearingDegrees(origin, target);
      let delta = Math.abs(headingToBuilding - pov.heading);
      if (delta > 180) delta = 360 - delta;
      if (delta > 28) continue;

      // Prefer buildings near the center of view and not too far away.
      const score = delta + distance / 40;
      if (!best || score < best.score) {
        best = { name: campusMarker.name, score };
      }
    }

    setStreetFacingName(best?.name ?? null);
  }

  useEffect(() => {
    if (!keyPresent || !mapContainerRef.current || mapRef.current) return;
    let cancelled = false;

    async function init() {
      try {
        const maps = await loadGoogleMaps();
        if (cancelled || !mapContainerRef.current) return;
        mapsApiRef.current = maps;

        const map = new maps.Map(mapContainerRef.current, {
          center: { lat: CARLETON_CENTER[1], lng: CARLETON_CENTER[0] },
          zoom: CARLETON_DEFAULT_ZOOM,
          mapTypeControl: false,
          fullscreenControl: true,
          streetViewControl: true,
          rotateControl: false,
          clickableIcons: false,
          gestureHandling: "greedy",
          restriction: {
            latLngBounds: {
              west: CARLETON_BOUNDS.west - 0.012,
              east: CARLETON_BOUNDS.east + 0.012,
              south: CARLETON_BOUNDS.south - 0.012,
              north: CARLETON_BOUNDS.north + 0.012,
            },
            strictBounds: false,
          },
          styles: [
            { featureType: "poi.business", stylers: [{ visibility: "off" }] },
            { featureType: "transit", elementType: "labels.icon", stylers: [{ visibility: "off" }] },
          ],
        });

        infoWindowRef.current = new maps.InfoWindow();
        mapRef.current = map;
        setApiReady(true);
      } catch (error) {
        if (!cancelled) {
          setLoadError(error instanceof Error ? error.message : "Could not load Google Maps.");
        }
      }
    }

    void init();
    return () => {
      cancelled = true;
      markersRef.current.forEach((marker) => marker.setMap(null));
      markersRef.current = [];
      clearStreetMarkers();
      streetPositionListenerRef.current?.remove();
      streetPositionListenerRef.current = null;
      infoWindowRef.current?.close();
      panoramaRef.current = null;
      mapRef.current = null;
      mapsApiRef.current = null;
    };
  }, [keyPresent]);

  useEffect(() => {
    const maps = mapsApiRef.current;
    const map = mapRef.current;
    if (!maps || !map || !apiReady) return;

    markersRef.current.forEach((marker) => marker.setMap(null));
    markersRef.current = [];

    for (const campusMarker of mapMarkers) {
      if (!campusMarker.building) continue;
      const building = campusMarker.building;
      const selected = building.id === selectedBuildingId;
      const count = countsRef.current.countsByBuilding?.get(building.id) ?? 0;
      const friendCount = countsRef.current.friendCountsByBuilding?.get(building.id) ?? 0;

      const marker = new maps.Marker({
        map,
        position: { lat: campusMarker.lat, lng: campusMarker.lng },
        title: campusMarker.name,
        zIndex: selected ? 1000 : count > 0 ? 500 : 1,
        icon: {
          path: maps.SymbolPath.CIRCLE,
          scale: selected ? 11 : 8,
          fillColor: selected ? "#c8102e" : "#ffd60a",
          fillOpacity: 1,
          strokeColor: "#0d121a",
          strokeWeight: 2,
        },
      });

      marker.addListener("mouseover", () => {
        setHover({
          markerId: campusMarker.id,
          code: campusMarker.code,
          name: campusMarker.name,
          count,
          friendCount,
        });
        infoWindowRef.current?.setContent(
          `<div class="campusMapPopupInner">
            <div class="campusMapPopupTitle">${escapeHtml(campusMarker.name)}</div>
            <div class="campusMapPopupMeta">${escapeHtml(campusMarker.code)}${
              count > 0 ? ` · ${count} events` : ""
            }${friendCount > 0 ? ` · ${friendCount} friends` : ""}</div>
          </div>`,
        );
        infoWindowRef.current?.open({ map, anchor: marker });
      });

      marker.addListener("mouseout", () => {
        setHover((current) => (current?.markerId === campusMarker.id ? null : current));
        infoWindowRef.current?.close();
      });

      marker.addListener("click", () => {
        onSelectRef.current(building);
      });

      markersRef.current.push(marker);
    }
  }, [apiReady, mapMarkers, selectedBuildingId, countsByBuilding, friendCountsByBuilding]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedBuildingId) return;
    const marker = markersByBuildingId.get(selectedBuildingId);
    if (!marker) return;
    map.panTo({ lat: marker.lat, lng: marker.lng });
    if ((map.getZoom() ?? 15) < 16) map.setZoom(16);
  }, [selectedBuildingId, markersByBuildingId]);

  async function openStreetNear(lat: number, lng: number, label: string) {
    if (!keyPresent) {
      setStreetError("Add VITE_GOOGLE_MAPS_API_KEY to enable Street View.");
      setStreetOpen(true);
      return;
    }

    setStreetBusy(true);
    setStreetError(null);
    setStreetLabel(label);
    setStreetOpen(true);

    try {
      const maps = mapsApiRef.current ?? (await loadGoogleMaps());
      mapsApiRef.current = maps;

      await new Promise((resolve) => requestAnimationFrame(() => resolve(undefined)));
      if (!streetContainerRef.current) return;

      const data = await findNearestStreetView(maps, { lat, lng }, 150);
      if (!data?.location?.latLng || !data.location.pano) {
        setStreetError("No Google Street View coverage near this spot yet.");
        return;
      }

      const panoLatLng = data.location.latLng;
      const lookAt = { lat, lng };
      const heading = bearingDegrees(
        { lat: panoLatLng.lat(), lng: panoLatLng.lng() },
        lookAt,
      );

      if (!panoramaRef.current) {
        panoramaRef.current = new maps.StreetViewPanorama(streetContainerRef.current, {
          pano: data.location.pano,
          position: panoLatLng,
          pov: { heading, pitch: 0 },
          zoom: 1,
          addressControl: false,
          fullscreenControl: true,
          motionTracking: false,
          enableCloseButton: false,
          linksControl: true,
          panControl: true,
          zoomControl: true,
        });
        mapRef.current?.setStreetView(panoramaRef.current);

        streetPositionListenerRef.current?.remove();
        streetPositionListenerRef.current = panoramaRef.current.addListener("position_changed", () => {
          syncStreetBuildingLabels();
        });
        panoramaRef.current.addListener("pov_changed", () => {
          updateFacingBuildingName();
        });
      } else {
        panoramaRef.current.setPano(data.location.pano);
        panoramaRef.current.setPosition(panoLatLng);
        panoramaRef.current.setPov({ heading, pitch: 0 });
        panoramaRef.current.setVisible(true);
      }

      mapRef.current?.panTo(panoLatLng);
      syncStreetBuildingLabels();
    } catch (error) {
      setStreetError(error instanceof Error ? error.message : "Could not open Street View.");
    } finally {
      setStreetBusy(false);
    }
  }

  useEffect(() => {
    if (!streetOpen) return;
    syncStreetBuildingLabels();
  }, [streetOpen, mapMarkers, selectedBuildingId, countsByBuilding, friendCountsByBuilding]);

  function closeStreet() {
    setStreetOpen(false);
    setStreetError(null);
    setStreetBusy(false);
    setStreetLabel(null);
    setStreetFacingName(null);
    clearStreetMarkers();
    if (panoramaRef.current) {
      panoramaRef.current.setVisible(false);
    }
    mapRef.current?.setStreetView(null);
  }

  async function walkAtSelectionOrCenter() {
    if (selectedBuildingId) {
      const marker = markersByBuildingId.get(selectedBuildingId);
      if (marker) {
        await openStreetNear(marker.lat, marker.lng, marker.name);
        return;
      }
    }
    if (hover) {
      const marker = mapMarkers.find((item) => item.id === hover.markerId);
      if (marker) {
        await openStreetNear(marker.lat, marker.lng, marker.name);
        return;
      }
    }
    await openStreetNear(CARLETON_CENTER[1], CARLETON_CENTER[0], "Carleton campus");
  }

  return (
    <div className="mapCard campusStreetCard">
      <div className="campusStreetToolbar">
        <div className="campusStreetHint">
          Hover a building for its name · click for events · drag the pegman or use Street View
        </div>
        <div className="campusStreetActions">
          <button type="button" className="campusStreetBtn" onClick={() => void walkAtSelectionOrCenter()} disabled={streetBusy || !keyPresent}>
            {streetOpen ? "Re-center Street View" : "Enter Street View"}
          </button>
          {streetOpen ? (
            <button type="button" className="campusStreetBtn subtle" onClick={closeStreet}>
              Close Street View
            </button>
          ) : null}
        </div>
      </div>

      {!keyPresent ? (
        <div className="campusStreetBanner" role="status">
          Google Street View needs an API key. Add <code>VITE_GOOGLE_MAPS_API_KEY</code> to <code>.env</code> (see README), enable
          the Maps JavaScript API, then restart Vite.
        </div>
      ) : null}

      {loadError ? (
        <div className="campusStreetBanner" role="alert">
          {loadError}
        </div>
      ) : null}

      <div className={`campusStreetLayout ${streetOpen ? "isSplit" : ""}`}>
        <div className="campusStreetMapPane" aria-label={ariaLabel}>
          <div ref={mapContainerRef} className="campusStreetMapCanvas" />
        </div>

        {streetOpen ? (
          <div className="campusStreetViewPane">
            <div className="campusStreetViewHeader">
              <div>
                <div className="campusStreetViewTitle">{streetLabel ?? "Street View"}</div>
                <div className="campusStreetViewMeta">
                  Building tags float in the panorama · click a tag for the full name
                </div>
              </div>
              <button type="button" className="campusStreetBtn subtle" onClick={closeStreet}>
                Close
              </button>
            </div>
            {streetFacingName ? (
              <div className="campusStreetFacing" role="status">
                Looking toward <strong>{streetFacingName}</strong>
              </div>
            ) : null}
            {streetBusy ? <div className="campusStreetStatus">Loading Street View…</div> : null}
            {streetError ? <div className="campusStreetStatus error">{streetError}</div> : null}
            <div ref={streetContainerRef} className="campusStreetViewer" />
            {selectedBuildingId || hover ? (
              <button
                type="button"
                className="campusStreetBtn walkHere"
                onClick={() => {
                  const marker =
                    (selectedBuildingId && markersByBuildingId.get(selectedBuildingId)) ||
                    (hover && mapMarkers.find((item) => item.id === hover.markerId)) ||
                    null;
                  if (marker) void openStreetNear(marker.lat, marker.lng, marker.name);
                }}
              >
                Walk near hovered / selected building
              </button>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
};
