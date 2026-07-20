import React, { useEffect, useMemo, useRef, useState } from "react";
import maplibregl, { GeoJSONSource, Map as MapLibreMap, Popup } from "maplibre-gl";
import { Viewer } from "mapillary-js";
import { Building } from "../../api/client";
import {
  CARLETON_BOUNDS,
  CARLETON_CENTER,
  CARLETON_DEFAULT_ZOOM,
  CampusMapMarker,
  getCampusMapMarkers,
} from "./campusMapData";
import { findNearestMapillaryImage, getMapillaryAccessToken } from "./mapillary";

import "maplibre-gl/dist/maplibre-gl.css";
import "mapillary-js/dist/mapillary.css";

type TooltipState = {
  markerId: string;
  code: string;
  name: string;
  count: number;
  friendCount: number;
  x: number;
  y: number;
};

type Props = {
  ariaLabel: string;
  buildings: Building[];
  countsByBuilding?: Map<string, number>;
  friendCountsByBuilding?: Map<string, number>;
  onSelectBuilding: (building: Building) => void;
  selectedBuildingId?: string | null;
};

const BUILDINGS_SOURCE = "campus-buildings";
const BUILDINGS_CIRCLE = "campus-buildings-circle";
const BUILDINGS_HALO = "campus-buildings-halo";

function markerFeatureCollection(markers: CampusMapMarker[], selectedBuildingId?: string | null) {
  return {
    type: "FeatureCollection" as const,
    features: markers
      .filter((marker) => marker.building)
      .map((marker) => ({
        type: "Feature" as const,
        id: marker.id,
        properties: {
          markerId: marker.id,
          buildingId: marker.building!.id,
          code: marker.code,
          name: marker.name,
          selected: marker.building!.id === selectedBuildingId ? 1 : 0,
        },
        geometry: {
          type: "Point" as const,
          coordinates: [marker.lng, marker.lat],
        },
      })),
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
  const mapRef = useRef<MapLibreMap | null>(null);
  const streetContainerRef = useRef<HTMLDivElement | null>(null);
  const viewerRef = useRef<Viewer | null>(null);
  const popupRef = useRef<Popup | null>(null);
  const walkPinRef = useRef<maplibregl.Marker | null>(null);

  const [tooltip, setTooltip] = useState<TooltipState | null>(null);
  const [streetOpen, setStreetOpen] = useState(false);
  const [streetBusy, setStreetBusy] = useState(false);
  const [streetError, setStreetError] = useState<string | null>(null);
  const [streetLabel, setStreetLabel] = useState<string | null>(null);
  const [tokenPresent] = useState(() => Boolean(getMapillaryAccessToken()));

  const mapMarkers = useMemo(() => getCampusMapMarkers(buildings), [buildings]);
  const markersById = useMemo(() => new Map(mapMarkers.map((m) => [m.id, m])), [mapMarkers]);
  const markersByBuildingId = useMemo(() => {
    const map = new Map<string, CampusMapMarker>();
    for (const marker of mapMarkers) {
      if (marker.building) map.set(marker.building.id, marker);
    }
    return map;
  }, [mapMarkers]);

  const countsRef = useRef({ countsByBuilding, friendCountsByBuilding });
  countsRef.current = { countsByBuilding, friendCountsByBuilding };

  const markersByIdRef = useRef(markersById);
  markersByIdRef.current = markersById;

  const onSelectRef = useRef(onSelectBuilding);
  onSelectRef.current = onSelectBuilding;

  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: {
        version: 8,
        glyphs: "https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf",
        sources: {
          osm: {
            type: "raster",
            tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
            tileSize: 256,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
          },
        },
        layers: [{ id: "osm", type: "raster", source: "osm" }],
      },
      center: CARLETON_CENTER,
      zoom: CARLETON_DEFAULT_ZOOM,
      maxBounds: [
        [CARLETON_BOUNDS.west - 0.01, CARLETON_BOUNDS.south - 0.01],
        [CARLETON_BOUNDS.east + 0.01, CARLETON_BOUNDS.north + 0.01],
      ],
      minZoom: 14,
      maxZoom: 19,
      attributionControl: {},
    });

    map.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), "top-right");
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 100 }), "bottom-left");

    popupRef.current = new maplibregl.Popup({
      closeButton: false,
      closeOnClick: false,
      offset: 14,
      className: "campusMapPopup",
    });

    map.on("load", () => {
      map.addSource(BUILDINGS_SOURCE, {
        type: "geojson",
        data: markerFeatureCollection(mapMarkers, selectedBuildingId),
      });

      map.addLayer({
        id: BUILDINGS_HALO,
        type: "circle",
        source: BUILDINGS_SOURCE,
        paint: {
          "circle-radius": ["case", ["==", ["get", "selected"], 1], 18, 14],
          "circle-color": "rgba(200, 16, 46, 0.18)",
          "circle-stroke-width": 0,
        },
      });

      map.addLayer({
        id: BUILDINGS_CIRCLE,
        type: "circle",
        source: BUILDINGS_SOURCE,
        paint: {
          "circle-radius": ["case", ["==", ["get", "selected"], 1], 10, 7],
          "circle-color": [
            "case",
            ["==", ["get", "selected"], 1],
            "#c8102e",
            "#ffd60a",
          ],
          "circle-stroke-width": 2,
          "circle-stroke-color": "#0d121a",
        },
      });

      // Codes appear in the hover popup; glyph fonts vary by tile host so we skip a label layer.
    });

    function showHover(features: maplibregl.MapGeoJSONFeature[], point: { x: number; y: number }) {
      const feature = features[0];
      if (!feature?.properties) return;
      const markerId = String(feature.properties.markerId);
      const marker = markersByIdRef.current.get(markerId);
      const buildingId = marker?.building?.id;
      const count = buildingId ? countsRef.current.countsByBuilding?.get(buildingId) ?? 0 : 0;
      const friendCount = buildingId ? countsRef.current.friendCountsByBuilding?.get(buildingId) ?? 0 : 0;
      const name = String(feature.properties.name ?? "");
      const code = String(feature.properties.code ?? "");

      setTooltip({
        markerId,
        code,
        name,
        count,
        friendCount,
        x: point.x,
        y: point.y,
      });

      const geometry = feature.geometry;
      if (geometry.type !== "Point") return;
      const coords = geometry.coordinates as [number, number];
      const escape = (value: string) =>
        value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      popupRef.current
        ?.setLngLat(coords)
        .setHTML(
          `<div class="campusMapPopupInner">
            <div class="campusMapPopupTitle">${escape(name)}</div>
            <div class="campusMapPopupMeta">${escape(code)}${count > 0 ? ` · ${count} events` : ""}${
              friendCount > 0 ? ` · ${friendCount} friends` : ""
            }</div>
          </div>`,
        )
        .addTo(map);

      map.getCanvas().style.cursor = "pointer";
    }

    map.on("mousemove", BUILDINGS_CIRCLE, (event) => {
      if (!event.features?.length) return;
      showHover(event.features, event.point);
    });

    map.on("mouseleave", BUILDINGS_CIRCLE, () => {
      setTooltip(null);
      popupRef.current?.remove();
      map.getCanvas().style.cursor = "";
    });

    map.on("click", BUILDINGS_CIRCLE, (event) => {
      const feature = event.features?.[0];
      if (!feature?.properties) return;
      const marker = markersByIdRef.current.get(String(feature.properties.markerId));
      if (marker?.building) onSelectRef.current(marker.building);
    });

    mapRef.current = map;

    return () => {
      popupRef.current?.remove();
      walkPinRef.current?.remove();
      map.remove();
      mapRef.current = null;
    };
    // Initialize once; marker data updates via effects below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const apply = () => {
      const source = map.getSource(BUILDINGS_SOURCE) as GeoJSONSource | undefined;
      if (!source) return;
      source.setData(markerFeatureCollection(mapMarkers, selectedBuildingId));
    };

    if (map.getSource(BUILDINGS_SOURCE)) apply();
    else map.once("load", apply);
  }, [mapMarkers, selectedBuildingId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedBuildingId) return;
    const marker = markersByBuildingId.get(selectedBuildingId);
    if (!marker) return;
    map.easeTo({ center: [marker.lng, marker.lat], zoom: Math.max(map.getZoom(), 16), duration: 650 });
  }, [selectedBuildingId, markersByBuildingId]);

  useEffect(() => {
    return () => {
      viewerRef.current?.remove();
      viewerRef.current = null;
    };
  }, []);

  async function openStreetNear(lat: number, lng: number, label: string) {
    if (!tokenPresent) {
      setStreetError("Add VITE_MAPILLARY_ACCESS_TOKEN to enable street walk.");
      setStreetOpen(true);
      return;
    }

    setStreetBusy(true);
    setStreetError(null);
    setStreetLabel(label);
    setStreetOpen(true);

    try {
      const hit = await findNearestMapillaryImage(lat, lng, 120);
      if (!hit) {
        setStreetError("No Mapillary street photos near this spot yet.");
        return;
      }

      await new Promise((resolve) => requestAnimationFrame(() => resolve(undefined)));
      if (!streetContainerRef.current) return;

      if (!viewerRef.current) {
        viewerRef.current = new Viewer({
          accessToken: getMapillaryAccessToken(),
          container: streetContainerRef.current,
          imageId: hit.id,
          component: {
            cover: false,
            bearing: true,
            direction: true,
            sequence: true,
            zoom: true,
          },
        });
      } else {
        await viewerRef.current.moveTo(hit.id);
      }

      const map = mapRef.current;
      if (map) {
        walkPinRef.current?.remove();
        walkPinRef.current = new maplibregl.Marker({ color: "#c8102e" })
          .setLngLat([hit.lng ?? lng, hit.lat ?? lat])
          .addTo(map);
      }
    } catch (error) {
      setStreetError(error instanceof Error ? error.message : "Could not open street view.");
    } finally {
      setStreetBusy(false);
    }
  }

  function closeStreet() {
    setStreetOpen(false);
    setStreetError(null);
    setStreetBusy(false);
    setStreetLabel(null);
    viewerRef.current?.remove();
    viewerRef.current = null;
    walkPinRef.current?.remove();
    walkPinRef.current = null;
  }

  async function walkAtSelectionOrCenter() {
    if (selectedBuildingId) {
      const marker = markersByBuildingId.get(selectedBuildingId);
      if (marker?.building) {
        await openStreetNear(marker.lat, marker.lng, marker.name);
        return;
      }
    }
    if (tooltip) {
      const marker = markersById.get(tooltip.markerId);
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
        <div className="campusStreetHint">Hover a building for its name · click for events</div>
        <div className="campusStreetActions">
          <button type="button" className="campusStreetBtn" onClick={() => void walkAtSelectionOrCenter()} disabled={streetBusy}>
            {streetOpen ? "Re-center street walk" : "Walk campus (Mapillary)"}
          </button>
          {streetOpen ? (
            <button type="button" className="campusStreetBtn subtle" onClick={closeStreet}>
              Close street view
            </button>
          ) : null}
        </div>
      </div>

      {!tokenPresent ? (
        <div className="campusStreetBanner" role="status">
          Street photos need a free Mapillary token. Add <code>VITE_MAPILLARY_ACCESS_TOKEN</code> to <code>.env</code> (see README), then restart Vite.
        </div>
      ) : null}

      <div className={`campusStreetLayout ${streetOpen ? "isSplit" : ""}`}>
        <div className="campusStreetMapPane" aria-label={ariaLabel}>
          <div ref={mapContainerRef} className="campusStreetMapCanvas" />
          {tooltip && !streetOpen ? (
            <div className="campusTooltip campusStreetTooltip" style={{ left: tooltip.x, top: tooltip.y }}>
              <div className="campusTooltipTitle">{tooltip.name}</div>
              <div className="campusTooltipMeta">{tooltip.code}</div>
              {tooltip.count > 0 ? <div className="campusTooltipMeta">{tooltip.count} active events</div> : null}
              {tooltip.friendCount > 0 ? <div className="campusTooltipMeta">{tooltip.friendCount} friends nearby</div> : null}
            </div>
          ) : null}
        </div>

        {streetOpen ? (
          <div className="campusStreetViewPane">
            <div className="campusStreetViewHeader">
              <div>
                <div className="campusStreetViewTitle">{streetLabel ?? "Street walk"}</div>
                <div className="campusStreetViewMeta">Drag to look around · use arrows to move</div>
              </div>
              <button type="button" className="campusStreetBtn subtle" onClick={closeStreet}>
                Close
              </button>
            </div>
            {streetBusy ? <div className="campusStreetStatus">Loading street imagery…</div> : null}
            {streetError ? <div className="campusStreetStatus error">{streetError}</div> : null}
            <div ref={streetContainerRef} className="campusStreetViewer" />
            {selectedBuildingId || tooltip ? (
              <button
                type="button"
                className="campusStreetBtn walkHere"
                onClick={() => {
                  const marker =
                    (selectedBuildingId && markersByBuildingId.get(selectedBuildingId)) ||
                    (tooltip && markersById.get(tooltip.markerId)) ||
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
