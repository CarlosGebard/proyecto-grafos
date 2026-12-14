"use client";

import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { RadioTower } from "lucide-react";
import type {
  ExpressionSpecification,
  GeoJSONSource,
  Map as MapLibreMap,
  MapLayerMouseEvent,
  StyleSpecification,
  Marker,
} from "maplibre-gl";
import type { SimulationLayers } from "@/components/atlas/simulation-layers";
import {
  PILOTS,
  type Pilot,
  type PilotId,
  type SimulationBundle,
} from "@/lib/pilots";
import { publicAsset } from "@/lib/utils";

export type MapFocus = {
  center: [number, number];
  zoom: number;
  bounds?: [number, number, number, number];
} | null;

export type MapZoomApi = {
  zoomIn: () => void;
  zoomOut: () => void;
  canZoomIn: () => boolean;
  canZoomOut: () => boolean;
  label: () => string;
} | null;

export type AntennaInspection = {
  id: string;
  population: number;
  uniquePopulation: number;
  connectedLinks: number;
} | null;

type ChileMapProps = {
  selectedId: string | null;
  onSelect: (pilot: Pilot) => void;
  focus: MapFocus;
  dimmed: boolean;
  dots: Partial<Record<PilotId, SimulationBundle["localities"]>> | null;
  simPilot: Pilot | null;
  simBundle: SimulationBundle | null;
  simStep: number;
  simLayers: SimulationLayers;
  zoomApi: { current: MapZoomApi };
  onZoomChange?: (zoom: number) => void;
  onAntennaSelect?: (inspection: AntennaInspection) => void;
};

type GeoJson = GeoJSON.FeatureCollection<GeoJSON.Geometry, GeoJSON.GeoJsonProperties>;
type AntennaMarker = { marker: Marker; element: HTMLButtonElement };

const EMPTY: GeoJson = { type: "FeatureCollection", features: [] };
const OVERVIEW_BOUNDS: [[number, number], [number, number]] = [
  [-77, -57],
  [-66, -17],
];
const TERRARIUM =
  "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png";
const ATLAS_MIN_ZOOM = 4;
const ATLAS_MAX_ZOOM = 7;
const SIMULATION_MAX_ZOOM = 15;

let protocolsReady = false;
let contourTileUrl: string | null = null;

const statusColor: ExpressionSpecification = [
  "match",
  ["get", "status"],
  2,
  "#10B981",
  1,
  "#F59E0B",
  "#F43F5E",
];

function featureCollection(
  features: GeoJSON.Feature<GeoJSON.Geometry, GeoJSON.GeoJsonProperties>[],
): GeoJson {
  return { type: "FeatureCollection", features };
}

function setData(map: MapLibreMap, id: string, data: GeoJSON.GeoJSON) {
  const source = map.getSource(id) as GeoJSONSource | undefined;
  if (source) source.setData(data);
  else map.addSource(id, { type: "geojson", data });
}

function setVisible(map: MapLibreMap, ids: string[], visible: boolean) {
  for (const id of ids) {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
    }
  }
}

function addSimulationLayers(map: MapLibreMap) {
  const add = (layer: Parameters<MapLibreMap["addLayer"]>[0]) => {
    if (!map.getLayer(layer.id)) map.addLayer(layer);
  };

  add({
    id: "sim-locality-fill",
    type: "fill",
    source: "sim-locality-polygons",
    paint: {
      "fill-color": [
        "match",
        ["get", "coverage_status"],
        "covered",
        "#10B981",
        "reachable_uncovered",
        "#F59E0B",
        "out_of_reach",
        "#F43F5E",
        "#64748B",
      ],
      "fill-opacity": 0.035,
    },
  });
  add({
    id: "sim-locality-outline",
    type: "line",
    source: "sim-locality-polygons",
    paint: {
      "line-color": "#94A3B8",
      "line-width": 0.65,
      "line-opacity": 0.2,
    },
  });
  add({
    id: "sim-density",
    type: "fill",
    source: "sim-density-source",
    paint: {
      "fill-color": [
        "interpolate",
        ["linear"],
        ["get", "pop_count"],
        0,
        "#FEF3C7",
        10,
        "#F59E0B",
        100,
        "#B91C1C",
      ],
      "fill-opacity": 0.42,
      "fill-outline-color": "rgba(255,255,255,0.08)",
    },
  });
  add({
    id: "sim-nominal",
    type: "line",
    source: "sim-nominal-source",
    paint: {
      "line-color": "#E2E8F0",
      "line-width": 1.15,
      "line-opacity": 0.55,
      "line-dasharray": [3, 3],
    },
  });
  add({
    id: "sim-viewshed-union",
    type: "fill",
    source: "sim-viewshed-union-source",
    paint: { "fill-color": "#10B981", "fill-opacity": 0.13 },
  });
  add({
    id: "sim-viewshed-union-outline",
    type: "line",
    source: "sim-viewshed-union-source",
    // La geometría LOS conserva muchos huecos pequeños del relieve. Un
    // borde intenso en cada anillo produce una retícula visual; el relleno
    // comunica la cobertura y este trazo queda sólo como referencia sutil.
    paint: { "line-color": "#6EE7B7", "line-width": 0.55, "line-opacity": 0.18 },
  });
  add({
    id: "sim-viewshed-selected",
    type: "fill",
    source: "sim-viewshed-source",
    filter: ["==", ["get", "antenna_id"], ""],
    paint: { "fill-color": "#34D399", "fill-opacity": 0.24 },
  });
  add({
    id: "sim-coverage-links",
    type: "line",
    source: "sim-coverage-source",
    paint: { "line-color": "#FDE68A", "line-width": 0.6, "line-opacity": 0.14 },
  });
  add({
    id: "sim-network-redundant",
    type: "line",
    source: "sim-network-source",
    filter: [
      "all",
      ["==", ["get", "feature_type"], "link"],
      ["==", ["get", "is_mst"], 0],
    ],
    paint: {
      "line-color": "#FB7185",
      "line-width": 1.3,
      "line-opacity": 0.48,
      "line-dasharray": [2, 2],
    },
  });
  add({
    id: "sim-network-glow",
    type: "line",
    source: "sim-network-source",
    filter: [
      "all",
      ["==", ["get", "feature_type"], "link"],
      ["==", ["get", "is_mst"], 1],
    ],
    paint: { "line-color": "#FB7185", "line-width": 5, "line-opacity": 0.12 },
  });
  add({
    id: "sim-network-mst",
    type: "line",
    source: "sim-network-source",
    filter: [
      "all",
      ["==", ["get", "feature_type"], "link"],
      ["==", ["get", "is_mst"], 1],
    ],
    paint: { "line-color": "#FDA4AF", "line-width": 2.4, "line-opacity": 0.92 },
  });
  add({
    id: "sim-unique-localities",
    type: "line",
    source: "sim-locality-polygons",
    filter: ["==", ["get", "serving_antennas"], ""],
    paint: { "line-color": "#FFFFFF", "line-width": 2.3, "line-opacity": 0.95 },
  });
  add({
    id: "sim-localities",
    type: "circle",
    source: "sim-locality-points",
    paint: {
      "circle-color": statusColor,
      "circle-radius": [
        "interpolate",
        ["linear"],
        ["sqrt", ["max", 1, ["get", "population"]]],
        1,
        3,
        40,
        8.5,
      ],
      "circle-opacity": ["match", ["get", "status"], 0, 0.72, 0.96],
      "circle-stroke-color": [
        "match",
        ["get", "status"],
        1,
        "#FEF3C7",
        0,
        "#FFE4E6",
        "#ECFDF5",
      ],
      "circle-stroke-width": ["match", ["get", "status"], 1, 2.2, 0, 1.2, 1.5],
    },
  });
  add({
    id: "sim-candidates",
    type: "circle",
    source: "sim-candidate-source",
    paint: {
      "circle-radius": ["match", ["get", "selected"], 1, 6, 3.5],
      "circle-color": ["match", ["get", "selected"], 1, "#F43F5E", "#E2E8F0"],
      "circle-opacity": ["match", ["get", "selected"], 1, 1, 0.72],
      "circle-stroke-color": "#0F172A",
      "circle-stroke-width": 1.2,
    },
  });
  add({
    id: "sim-antennas",
    type: "circle",
    source: "sim-network-source",
    filter: ["==", ["get", "feature_type"], "antenna"],
    paint: {
      "circle-radius": 9,
      "circle-color": "#BE123C",
      "circle-stroke-color": "#FFF1F2",
      "circle-stroke-width": 2.5,
      "circle-opacity": 0,
      "circle-stroke-opacity": 0,
    },
  });
}

function inspectAntenna(
  map: MapLibreMap,
  properties: GeoJSON.GeoJsonProperties | null | undefined,
  antennaRef: React.MutableRefObject<ChileMapProps["onAntennaSelect"]>,
) {
  const id = String(properties?.antenna_id ?? "");
  if (!id) return;
  map.setFilter("sim-viewshed-selected", ["==", ["get", "antenna_id"], id]);
  map.setFilter("sim-unique-localities", [
    "all",
    ["==", ["get", "serving_count"], 1],
    ["==", ["get", "serving_antennas"], id],
  ]);
  if (map.getLayer("sim-buildings-unique")) {
    map.setFilter("sim-buildings-unique", [
      "all",
      ["==", ["get", "serving_count"], 1],
      ["==", ["get", "serving_antennas"], id],
    ]);
  }
  setVisible(map, ["sim-viewshed-union", "sim-viewshed-union-outline"], false);
  setVisible(map, ["sim-network-redundant"], true);
  setVisible(map, ["sim-viewshed-selected", "sim-unique-localities"], true);
  antennaRef.current?.({
    id,
    population: Number(properties?.population ?? 0),
    uniquePopulation: Number(properties?.unique_population ?? 0),
    connectedLinks: Number(properties?.connected_links ?? 0),
  });
}

async function readGeoJson(url: string): Promise<GeoJSON.GeoJSON> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${response.status} ${url}`);
  return response.json() as Promise<GeoJSON.GeoJSON>;
}

export function ChileMap({
  selectedId,
  onSelect,
  focus,
  dimmed,
  dots,
  simPilot,
  simBundle,
  simStep,
  simLayers,
  zoomApi,
  onZoomChange,
  onAntennaSelect,
}: ChileMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const antennaMarkersRef = useRef<AntennaMarker[]>([]);
  const simVisibilityRef = useRef({ active: false, step: 0, network: false });
  const onSelectRef = useRef(onSelect);
  const antennaRef = useRef(onAntennaSelect);
  const [mapReady, setMapReady] = useState(false);
  onSelectRef.current = onSelect;
  antennaRef.current = onAntennaSelect;
  simVisibilityRef.current = {
    active: Boolean(simBundle),
    step: simStep,
    network: simLayers.network,
  };

  useEffect(() => {
    let cancelled = false;
    let observer: ResizeObserver | null = null;
    void (async () => {
      const maplibregl = await import("maplibre-gl");
      const [{ Protocol }, contour] = await Promise.all([
        import("pmtiles"),
        import("maplibre-contour"),
      ]);
      if (cancelled || !containerRef.current || mapRef.current) return;
      maplibregl.setWorkerUrl(
        new URL(
          "maplibre-gl/dist/maplibre-gl-worker.mjs",
          import.meta.url,
        ).toString(),
      );
      if (!protocolsReady) {
        maplibregl.addProtocol("pmtiles", new Protocol().tile);
        const dem = new contour.default.DemSource({
          id: "austral-dem",
          url: TERRARIUM,
          encoding: "terrarium",
          minzoom: 0,
          maxzoom: 14,
          worker: true,
          cacheSize: 80,
        });
        dem.setupMaplibre(maplibregl);
        contourTileUrl = dem.contourProtocolUrl({
          thresholds: {
            8: [250, 1000],
            11: [100, 500],
            13: [50, 250],
            14: [50, 250],
          },
          contourLayer: "contours",
          elevationKey: "ele",
          levelKey: "level",
        });
        protocolsReady = true;
      }

      const style: StyleSpecification = {
        version: 8,
        sources: {
          "terrarium-dem": {
            type: "raster-dem",
            tiles: [TERRARIUM],
            encoding: "terrarium",
            tileSize: 256,
            maxzoom: 15,
            attribution: "Elevation Tiles / AWS Terrain Tiles",
          },
          "hillshade-dem": {
            type: "raster-dem",
            tiles: [TERRARIUM],
            encoding: "terrarium",
            tileSize: 256,
            maxzoom: 15,
          },
        },
        layers: [
          {
            id: "background",
            type: "background",
            paint: { "background-color": "#111827" },
          },
          {
            id: "hillshade",
            type: "hillshade",
            source: "hillshade-dem",
            paint: {
              "hillshade-shadow-color": "#111827",
              "hillshade-highlight-color": "#94A3B8",
              "hillshade-accent-color": "#334155",
              "hillshade-exaggeration": 0.3,
            },
          },
        ],
      };
      const map = new maplibregl.Map({
        container: containerRef.current,
        style,
        bounds: OVERVIEW_BOUNDS,
        fitBoundsOptions: { padding: 24 },
        minZoom: ATLAS_MIN_ZOOM,
        maxZoom: ATLAS_MAX_ZOOM,
        attributionControl: { compact: true },
        cooperativeGestures: false,
        pitchWithRotate: true,
        dragRotate: true,
      });
      map.doubleClickZoom.disable();
      map.scrollZoom.setWheelZoomRate(1 / 650);
      map.touchZoomRotate.disableRotation();
      map.on("error", (event) => {
        const message = event.error?.message ?? "error desconocido";
        if (message.includes("fetchContourTile")) {
          console.warn(`MapLibre contours: ${message}`);
        } else {
          console.error(`MapLibre: ${message}`);
        }
      });
      mapRef.current = map;
      observer = new ResizeObserver(() => map.resize());
      observer.observe(containerRef.current);

      map.on("load", async () => {
        if (cancelled) return;
        if (contourTileUrl) {
          map.addSource("contours", {
            type: "vector",
            tiles: [contourTileUrl],
            maxzoom: 14,
          });
          map.addLayer({
            id: "contour-lines",
            type: "line",
            source: "contours",
            "source-layer": "contours",
            paint: {
              "line-color": "rgba(148,163,184,0.2)",
              "line-width": ["match", ["get", "level"], 1, 0.9, 0.4],
            },
          });
          map.addLayer({
            id: "contour-labels",
            type: "symbol",
            source: "contours",
            "source-layer": "contours",
            filter: [">", ["get", "level"], 0],
            minzoom: 10,
            layout: {
              "symbol-placement": "line",
              "text-size": 9,
              "text-field": ["concat", ["to-string", ["get", "ele"]], " m"],
            },
            paint: {
              "text-color": "#CBD5E1",
              "text-halo-color": "rgba(15,23,42,0.9)",
              "text-halo-width": 1,
            },
          });
        }
        const chile = await readGeoJson(publicAsset("/data/chile.json"));
        setData(map, "chile", chile);
        map.addLayer({
          id: "chile-outline",
          type: "line",
          source: "chile",
          paint: {
            "line-color": "#F8FAFC",
            "line-width": 1.2,
            "line-opacity": 0.7,
          },
        });

        const pilots = featureCollection(
          PILOTS.map((pilot) => ({
            type: "Feature",
            geometry: { type: "Point", coordinates: pilot.center },
            properties: { id: pilot.id, name: pilot.name },
          })),
        );
        setData(map, "pilots", pilots);
        map.addLayer({
          id: "pilot-halo",
          type: "circle",
          source: "pilots",
          filter: ["==", ["get", "id"], "metropolitana"],
          paint: {
            "circle-radius": 13,
            "circle-color": "#F8FAFC",
            "circle-opacity": 0.16,
          },
        });
        map.addLayer({
          id: "pilot-points",
          type: "circle",
          source: "pilots",
          filter: ["==", ["get", "id"], "metropolitana"],
          paint: {
            "circle-radius": 5,
            "circle-color": "#F8FAFC",
            "circle-stroke-color": "#0F172A",
            "circle-stroke-width": 1.5,
          },
        });
        // Yumbel y Biobío colapsan sobre el mismo píxel a escala país.
        // Capas separadas permiten desplazar cada símbolo sin cambiar la
        // coordenada real usada para abrir y encuadrar la simulación.
        for (const [id, translate] of [
          ["yumbel", [-16, -10]],
          ["biobio", [16, 10]],
        ] as const) {
          map.addLayer({
            id: `pilot-halo-${id}`,
            type: "circle",
            source: "pilots",
            filter: ["==", ["get", "id"], id],
            paint: {
              "circle-radius": 13,
              "circle-color": "#F8FAFC",
              "circle-opacity": 0.16,
              "circle-translate": [...translate],
              "circle-translate-anchor": "viewport",
            },
          });
          map.addLayer({
            id: `pilot-points-${id}`,
            type: "circle",
            source: "pilots",
            filter: ["==", ["get", "id"], id],
            paint: {
              "circle-radius": 5,
              "circle-color": "#F8FAFC",
              "circle-stroke-color": "#0F172A",
              "circle-stroke-width": 1.5,
              "circle-translate": [...translate],
              "circle-translate-anchor": "viewport",
            },
          });
        }
        map.addLayer({
          id: "pilot-labels",
          type: "symbol",
          source: "pilots",
          layout: {
            "text-field": ["get", "name"],
            "text-size": 11,
            "text-anchor": [
              "match",
              ["get", "id"],
              "yumbel",
              "bottom-right",
              "biobio",
              "top-left",
              "left",
            ],
            "text-offset": [
              "match",
              ["get", "id"],
              "yumbel",
              ["literal", [-1.2, -1.4]],
              "biobio",
              ["literal", [1.2, 1.4]],
              ["literal", [1.1, 0]],
            ],
          },
          paint: {
            "text-color": "#F8FAFC",
            "text-halo-color": "#0F172A",
            "text-halo-width": 1.5,
          },
        });
        const selectPilot = (event: MapLayerMouseEvent) => {
          const id = event.features?.[0]?.properties?.id as string | undefined;
          const pilot = PILOTS.find((item) => item.id === id);
          if (pilot) onSelectRef.current(pilot);
        };
        for (const layer of [
          "pilot-points",
          "pilot-points-yumbel",
          "pilot-points-biobio",
        ]) {
          map.on("click", layer, selectPilot);
          map.on("mouseenter", layer, () => {
            map.getCanvas().style.cursor = "pointer";
          });
          map.on("mouseleave", layer, () => {
            map.getCanvas().style.cursor = "";
          });
        }

        for (const source of [
          "atlas-dots",
          "sim-locality-polygons",
          "sim-density-source",
          "sim-nominal-source",
          "sim-viewshed-union-source",
          "sim-viewshed-source",
          "sim-coverage-source",
          "sim-network-source",
          "sim-locality-points",
          "sim-candidate-source",
        ]) {
          setData(map, source, EMPTY);
        }
        map.addLayer({
          id: "atlas-dots",
          type: "circle",
          source: "atlas-dots",
          paint: {
            "circle-radius": [
              "interpolate",
              ["linear"],
              ["zoom"],
              4,
              1.4,
              7,
              3.4,
            ],
            "circle-color": "#F8FAFC",
            "circle-opacity": 0.48,
          },
        });
        addSimulationLayers(map);
        map.on("click", "sim-antennas", (event: MapLayerMouseEvent) => {
          inspectAntenna(map, event.features?.[0]?.properties, antennaRef);
        });
        map.on("mouseenter", "sim-antennas", () => {
          map.getCanvas().style.cursor = "pointer";
        });
        map.on("mouseleave", "sim-antennas", () => {
          map.getCanvas().style.cursor = "";
        });
        zoomApi.current = {
          zoomIn: () => map.zoomIn({ duration: 250 }),
          zoomOut: () => map.zoomOut({ duration: 250 }),
          canZoomIn: () => map.getZoom() < map.getMaxZoom() - 0.01,
          canZoomOut: () => map.getZoom() > map.getMinZoom() + 0.01,
          label: () => {
            const min = map.getMinZoom();
            const max = map.getMaxZoom();
            const value = Math.round(map.getZoom());
            return `NIVEL ${value - min + 1} DE ${max - min + 1}`;
          },
        };
        map.on("zoomend", () => onZoomChange?.(map.getZoom()));
        setMapReady(true);
      });
    })();
    return () => {
      cancelled = true;
      observer?.disconnect();
      for (const item of antennaMarkersRef.current) {
        item.marker.remove();
      }
      antennaMarkersRef.current = [];
      zoomApi.current = null;
      mapRef.current?.remove();
      mapRef.current = null;
    };
  }, [onZoomChange, zoomApi]);

  useEffect(() => {
    const map = mapRef.current;
    if (!mapReady || !map) return;
    const features: GeoJSON.Feature<GeoJSON.Point>[] = [];
    if (dots) {
      for (const values of Object.values(dots)) {
        for (const [longitude, latitude, population, status] of values ?? []) {
          features.push({
            type: "Feature",
            geometry: { type: "Point", coordinates: [longitude, latitude] },
            properties: { population, status },
          });
        }
      }
    }
    setData(map, "atlas-dots", featureCollection(features));
  }, [dots, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!mapReady || !map) return;
    if (simPilot) {
      // Al entrar, ampliar primero el techo: el nuevo mínimo (8) supera el
      // maxZoom del atlas (7).
      map.setMaxZoom(SIMULATION_MAX_ZOOM);
      map.setMinZoom(8);
    } else {
      // Al salir se aplica el orden inverso. Bajar maxZoom a 7 mientras el
      // minZoom aún vale 8 provoca una excepción en MapLibre.
      map.setMinZoom(ATLAS_MIN_ZOOM);
      map.setMaxZoom(ATLAS_MAX_ZOOM);
    }
    if (focus?.bounds) {
      map.fitBounds(
        [
          [focus.bounds[0], focus.bounds[1]],
          [focus.bounds[2], focus.bounds[3]],
        ],
        {
          padding: { top: 55, right: 55, bottom: 55, left: 360 },
          maxZoom: 12.5,
          duration: 1050,
          pitch: 38,
          bearing: -8,
        },
      );
      map.setTerrain({ source: "terrarium-dem", exaggeration: 1.3 });
    } else {
      map.setTerrain(null);
      map.fitBounds(OVERVIEW_BOUNDS, {
        padding: 24,
        pitch: 0,
        bearing: 0,
        duration: 850,
      });
    }
  }, [focus, mapReady, simPilot]);

  useEffect(() => {
    const map = mapRef.current;
    if (!mapReady || !map) return;
    const atlasVisible = !simBundle;
    setVisible(
      map,
      [
        "pilot-halo",
        "pilot-halo-yumbel",
        "pilot-halo-biobio",
        "pilot-points",
        "pilot-points-yumbel",
        "pilot-points-biobio",
        "pilot-labels",
        "atlas-dots",
      ],
      atlasVisible,
    );
    for (const layer of [
      "pilot-points",
      "pilot-points-yumbel",
      "pilot-points-biobio",
    ]) {
      if (!map.getLayer(layer)) continue;
      map.setPaintProperty(layer, "circle-opacity", dimmed ? 0.28 : 1);
      map.setPaintProperty(layer, "circle-stroke-width", [
        "match",
        ["get", "id"],
        selectedId ?? "",
        3,
        1.5,
      ]);
    }
  }, [dimmed, mapReady, selectedId, simBundle]);

  useEffect(() => {
    const map = mapRef.current;
    if (!mapReady || !map || !simBundle || !simPilot) return;
    let cancelled = false;
    const localities = featureCollection(
      simBundle.localities.map(
        ([longitude, latitude, population, status], index) => ({
          type: "Feature",
          id: index,
          geometry: { type: "Point", coordinates: [longitude, latitude] },
          properties: { population, status },
        }),
      ),
    );
    const candidates = featureCollection(
      simBundle.candidates.map(
        ([longitude, latitude, radius, selected], index) => ({
          type: "Feature",
          id: index,
          geometry: { type: "Point", coordinates: [longitude, latitude] },
          properties: { radius, selected },
        }),
      ),
    );
    const coverage = featureCollection(
      simBundle.coverageEdges.map(([candidate, locality]) => ({
        type: "Feature",
        geometry: {
          type: "LineString",
          coordinates: [
            simBundle.candidates[candidate].slice(0, 2) as [number, number],
            simBundle.localities[locality].slice(0, 2) as [number, number],
          ],
        },
        properties: { selected: simBundle.candidates[candidate][3] },
      })),
    );
    setData(map, "sim-locality-points", localities);
    setData(map, "sim-candidate-source", candidates);
    setData(map, "sim-coverage-source", coverage);
    for (const source of [
      "sim-locality-polygons",
      "sim-density-source",
      "sim-nominal-source",
      "sim-viewshed-union-source",
      "sim-viewshed-source",
      "sim-network-source",
    ]) {
      setData(map, source, EMPTY);
    }
    antennaRef.current?.(null);

    const base = `/data/pilots/${simPilot.id}/viz`;
    void (async () => {
      const response = await fetch(publicAsset(`${base}/viz-manifest.json`));
      const manifest = response.ok
        ? ((await response.json()) as { artifacts?: Record<string, unknown> })
        : null;
      const loadArtifact = (name: string) =>
        manifest?.artifacts?.[name]
          ? readGeoJson(publicAsset(`${base}/${name}`))
          : Promise.resolve(EMPTY);
      const [polygons, nominal, network, density] = await Promise.all([
          loadArtifact("localities.geojson"),
          loadArtifact("nominal_radii.geojson"),
          loadArtifact("solution_network.geojson"),
          loadArtifact("ghs_pop.geojson"),
        ]);
      if (cancelled) return;
        setData(map, "sim-locality-polygons", polygons as GeoJSON.GeoJSON);
        setData(map, "sim-nominal-source", nominal as GeoJSON.GeoJSON);
        setData(map, "sim-network-source", network as GeoJSON.GeoJSON);
        setData(map, "sim-density-source", density as GeoJSON.GeoJSON);
        for (const item of antennaMarkersRef.current) {
          item.marker.remove();
        }
        antennaMarkersRef.current = [];
        const maplibregl = await import("maplibre-gl");
        const networkFeatures =
          network.type === "FeatureCollection" ? network.features : [];
        for (const feature of networkFeatures) {
          if (
            feature.geometry?.type !== "Point" ||
            feature.properties?.feature_type !== "antenna"
          ) {
            continue;
          }
          const element = document.createElement("button");
          element.type = "button";
          element.className = "simulation-antenna-marker";
          const visibility = simVisibilityRef.current;
          element.hidden = !(
            visibility.active &&
            visibility.step >= 3 &&
            visibility.network
          );
          element.setAttribute(
            "aria-label",
            `Inspeccionar antena ${String(feature.properties.antenna_id)}`,
          );
          const root = createRoot(element);
          root.render(<RadioTower aria-hidden size={20} strokeWidth={2} />);
          element.addEventListener("click", () => {
            document
              .querySelectorAll(".simulation-antenna-marker.is-selected")
              .forEach((node) => node.classList.remove("is-selected"));
            element.classList.add("is-selected");
            inspectAntenna(map, feature.properties, antennaRef);
          });
          const marker = new maplibregl.Marker({ element, anchor: "center" })
            .setLngLat(feature.geometry.coordinates as [number, number])
            .addTo(map);
          antennaMarkersRef.current.push({ marker, element });
        }
      const hasBuildings = Boolean(manifest?.artifacts?.["buildings.pmtiles"]);
      for (const layer of ["sim-buildings-unique", "sim-buildings"]) {
        if (map.getLayer(layer)) map.removeLayer(layer);
      }
      if (map.getSource("sim-buildings")) map.removeSource("sim-buildings");
      if (hasBuildings) {
          map.addSource("sim-buildings", {
            type: "vector",
            url: `pmtiles://${window.location.origin}${publicAsset(`${base}/buildings.pmtiles`)}`,
            attribution: "Google Open Buildings v3 · CC BY 4.0",
          });
          map.addLayer({
            id: "sim-buildings",
            type: "fill-extrusion",
            source: "sim-buildings",
            "source-layer": "buildings",
            minzoom: 12.5,
            paint: {
              "fill-extrusion-color": [
                "match",
                ["get", "coverage_status"],
                "covered",
                "#10B981",
                "reachable_uncovered",
                "#F59E0B",
                "#F43F5E",
              ],
              "fill-extrusion-height": [
                "min",
                18,
                [
                  "max",
                  3.5,
                  ["*", 0.6, ["^", ["get", "area_in_meters"], 0.5]],
                ],
              ],
              "fill-extrusion-opacity": 0.78,
            },
          });
          map.addLayer({
            id: "sim-buildings-unique",
            type: "fill-extrusion",
            source: "sim-buildings",
            "source-layer": "buildings",
            minzoom: 12.5,
            filter: ["==", ["get", "serving_antennas"], ""],
            paint: {
              "fill-extrusion-color": "#FFF1F2",
              "fill-extrusion-height": [
                "+",
                1.5,
                [
                  "min",
                  18,
                  [
                    "max",
                    3.5,
                    ["*", 0.6, ["^", ["get", "area_in_meters"], 0.5]],
                  ],
                ],
              ],
              "fill-extrusion-opacity": 0.96,
            },
          });
      }
    })();
    return () => {
      cancelled = true;
      for (const item of antennaMarkersRef.current) {
        item.marker.remove();
      }
      antennaMarkersRef.current = [];
    };
  }, [mapReady, simBundle, simPilot]);

  useEffect(() => {
    const map = mapRef.current;
    if (!mapReady || !map || !simPilot || simStep < 2) return;
    let cancelled = false;
    const base = `/data/pilots/${simPilot.id}/viz`;
    void (async () => {
      const response = await fetch(publicAsset(`${base}/viz-manifest.json`));
      if (!response.ok) return;
      const manifest = (await response.json()) as {
        artifacts?: Record<string, unknown>;
      };
      const union = manifest.artifacts?.["viewshed_solution_union.geojson"]
        ? await readGeoJson(publicAsset(`${base}/viewshed_solution_union.geojson`))
        : EMPTY;
      if (cancelled) return;
      setData(map, "sim-viewshed-union-source", union);
      if (simStep >= 3) {
        const solutionViewsheds = manifest.artifacts?.[
          "viewsheds_solution_individual.geojson"
        ]
          ? "viewsheds_solution_individual.geojson"
          : manifest.artifacts?.["viewsheds_individual.geojson"]
            ? "viewsheds_individual.geojson"
            : null;
        const individual = solutionViewsheds
          ? await readGeoJson(publicAsset(`${base}/${solutionViewsheds}`))
          : EMPTY;
        if (!cancelled) setData(map, "sim-viewshed-source", individual);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [mapReady, simPilot, simStep]);

  useEffect(() => {
    const map = mapRef.current;
    if (!mapReady || !map) return;
    const active = Boolean(simBundle);
    setVisible(
      map,
      ["sim-locality-fill", "sim-locality-outline", "sim-localities"],
      active && simLayers.population,
    );
    setVisible(map, ["sim-density"], active && simLayers.populationDensity);
    setVisible(map, ["sim-nominal"], active && simLayers.nominalRange);
    setVisible(
      map,
      ["sim-viewshed-union", "sim-viewshed-union-outline"],
      active && simLayers.losCoverage,
    );
    if (map.getLayer("sim-viewshed-union")) {
      map.setPaintProperty(
        "sim-viewshed-union",
        "fill-opacity",
        simStep === 2 ? 0.24 : 0.13,
      );
    }
    setVisible(
      map,
      ["sim-viewshed-selected", "sim-unique-localities"],
      false,
    );
    setVisible(
      map,
      ["sim-coverage-links"],
      false,
    );
    setVisible(
      map,
      ["sim-network-glow", "sim-network-mst", "sim-antennas"],
      active && simStep >= 3 && simLayers.network,
    );
    for (const item of antennaMarkersRef.current) {
      item.element.hidden = !(active && simStep >= 3 && simLayers.network);
    }
    setVisible(map, ["sim-network-redundant"], false);
    setVisible(
      map,
      ["sim-candidates"],
      active && simStep >= 1 && simStep < 3,
    );
    setVisible(
      map,
      ["sim-buildings", "sim-buildings-unique"],
      active && simLayers.buildings,
    );
    if (map.getLayer("sim-nominal")) {
      map.setFilter(
        "sim-nominal",
        simStep >= 2 ? ["==", ["get", "selected"], true] : null,
      );
    }
    if (map.getLayer("sim-candidates")) {
      map.setFilter(
        "sim-candidates",
        simStep === 2 ? ["==", ["get", "selected"], true] : null,
      );
    }
  }, [mapReady, simBundle, simLayers, simStep]);

  return (
    <div
      className="absolute inset-0"
      aria-label="Mapa geoespacial interactivo"
    >
      <div ref={containerRef} className="h-full w-full" />
    </div>
  );
}
