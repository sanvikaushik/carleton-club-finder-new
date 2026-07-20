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
  const infoWindowRef = useRef<google.maps.InfoWindow | null>(null);
  const mapsApiRef = useRef<typeof google.maps | null>(null);

  const [apiReady, setApiReady] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [streetOpen, setStreetOpen] = useState(false);
  const [streetBusy, setStreetBusy] = useState(false);
  const [streetError, setStreetError] = useState<string | null>(null);
  const [streetLabel, setStreetLabel] = useState<string | null>(null);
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

      if (!panoramaRef.current) {
        panoramaRef.current = new maps.StreetViewPanorama(streetContainerRef.current, {
          pano: data.location.pano,
          position: data.location.latLng,
          pov: { heading: 0, pitch: 0 },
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
      } else {
        panoramaRef.current.setPano(data.location.pano);
        panoramaRef.current.setPosition(data.location.latLng);
        panoramaRef.current.setVisible(true);
      }

      mapRef.current?.panTo(data.location.latLng);
    } catch (error) {
      setStreetError(error instanceof Error ? error.message : "Could not open Street View.");
    } finally {
      setStreetBusy(false);
    }
  }

  function closeStreet() {
    setStreetOpen(false);
    setStreetError(null);
    setStreetBusy(false);
    setStreetLabel(null);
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
                <div className="campusStreetViewMeta">Drag to look around · click arrows to walk</div>
              </div>
              <button type="button" className="campusStreetBtn subtle" onClick={closeStreet}>
                Close
              </button>
            </div>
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
