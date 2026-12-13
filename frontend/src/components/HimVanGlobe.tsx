'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import * as maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { AlertTriangle, Compass, Droplets, Flame, Layers, Minus, Plus, X } from 'lucide-react';
import { attachTerrain, TERRAIN_SOURCE, type TerrainStatus } from '@/lib/map-terrain';
import { installTerrainTileProtocol } from '@/lib/terrain-tiles';
import { MAP_THEME } from '@/lib/mapTheme';
import WindBar from '@/components/WindBar';
import { useHimVanStore } from '@/lib/store';
import { api, type AlertItem } from '@/lib/api';
import {
  circlePolygonGeoJson,
  extractCoords,
  findNearestSettlement,
  haversineKm,
  spreadConeGeoJson,
  UTTARAKHAND_BOUNDARY_FC,
  UTTARAKHAND_FOREST_COVER_FC,
  UTTARAKHAND_OUTSIDE_MASK_FC,
  UTTARAKHAND_RIVERS_FC,
  UTTARAKHAND_ROADS_FC,
  UTTARAKHAND_SETTLEMENTS_FC,
} from '@/data/uttarakhand';

interface HimVanGlobeProps {
  alerts: AlertItem[];
  onLayersData?: (freshness: Record<string, { age_minutes: number | null; stale: boolean; status: string }>) => void;
  onSelectAlert?: (alertId: number) => void;
  flyTarget?: { lng: number; lat: number; zoom?: number; pitch?: number; bearing?: number } | null;
  onMeasureResult?: (res: { distanceKm: number; areaHa: number; points: number[][] } | null) => void;
  onDrawGeoJson?: (fc: GeoJSON.FeatureCollection) => void;
}

export default function HimVanGlobe({
  alerts,
  onLayersData,
  onSelectAlert,
  flyTarget,
  onMeasureResult,
  onDrawGeoJson,
}: HimVanGlobeProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const detachTerrainRef = useRef<(() => void) | null>(null);
  const satelliteStyleRestoreRef = useRef<Map<string, () => void>>(new Map());
  const [mapReady, setMapReady] = useState(false);
  const [introActive, setIntroActive] = useState(true);
  const [satelliteCurtain, setSatelliteCurtain] = useState(() => useHimVanStore.getState().basemapMode === 'hybrid');
  const [is3D, setIs3D] = useState(true);
  const [bearing, setBearing] = useState<number>(MAP_THEME.defaultCamera.bearing);
  const [, setTerrainStatus] = useState<TerrainStatus>('idle');
  const [calloutCoords, setCalloutCoords] = useState<
    Array<{
      alert: AlertItem;
      x: number;
      y: number;
      line1: string;
      line2: string;
      isFire: boolean;
    }>
  >([]);
  const [hoveredAlertId, setHoveredAlertId] = useState<number | null>(null);
  const [hoverTooltip, setHoverTooltip] = useState<{ x: number; y: number; title: string; subtitle: string } | null>(null);
  const [selectedRiver, setSelectedRiver] = useState<{ name: string; order: number; lengthKm: number } | null>(null);
  const [legendOpen, setLegendOpen] = useState(false);
  const measurePtsRef = useRef<[number, number][]>([]);
  const fireNodesRef = useRef<
    Array<{
      alert: AlertItem;
      lon: number;
      lat: number;
      isFire: boolean;
      color: string;
    }>
  >([]);

  const {
    layers,
    terrainExaggeration,
    basemapMode,
    proximityRadiusKm,
    dayNight,
    lowGraphics,
    measureActive,
    drawActive,
    selectedAlertId,
    timelineIndex,
    token,
  } = useHimVanStore();

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    maplibregl.setWorkerUrl(`/vendor/maplibre/${maplibregl.getVersion()}/maplibre-gl-worker.mjs`);
    installTerrainTileProtocol(maplibregl.addProtocol);

    // Start on global view for short cinematic intro -> fly down into Uttarakhand
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json',
      center: [79.0, 22.0],
      zoom: 2.4,
      pitch: 15,
      bearing: 0,
      minZoom: 1.5,
      maxZoom: 22,
      maxPitch: 68,
      attributionControl: false,
      transformRequest: (url) => {
        try {
          const parsed = new URL(url, window.location.origin);
          if (
            parsed.protocol === 'https:' &&
            (parsed.hostname === 'basemaps.cartocdn.com' || parsed.hostname.endsWith('.basemaps.cartocdn.com'))
          ) {
            return { url: `/api/proxy-tiles?url=${encodeURIComponent(parsed.toString())}` };
          }
        } catch {
          // ignore
        }
        return { url };
      },
    });
    mapRef.current = map;

    let disposed = false;
    const timers: number[] = [];
    const schedule = (fn: () => void, ms: number) => {
      const id = window.setTimeout(() => {
        if (!disposed) fn();
      }, ms);
      timers.push(id);
      return id;
    };

    map.on('rotate', () => setBearing(Math.round(map.getBearing())));

    map.on('load', () => {
      const startInSatellite = useHimVanStore.getState().basemapMode === 'hybrid';
      map.setProjection({ type: 'globe' });

      // Retint CARTO Dark Matter base into calm dark blue-grey command palette & soften built-in labels
      const retint = (id: string, prop: 'background-color' | 'fill-color' | 'text-opacity' | 'text-color', val: string | number) => {
        if (map.getLayer(id)) map.setPaintProperty(id, prop, val);
      };
      retint('background', 'background-color', MAP_THEME.bg);
      retint('landcover', 'fill-color', MAP_THEME.landBase);
      retint('park_national_park', 'fill-color', MAP_THEME.landBase);
      retint('park_nature_reserve', 'fill-color', MAP_THEME.landBase);
      retint('water', 'fill-color', '#0a192c');
      for (const lblId of ['place_state', 'place_country_1', 'place_country_2', 'place_town', 'place_villages', 'place_hamlet', 'place_suburbs']) {
        retint(lblId, 'text-opacity', 0.42);
        retint(lblId, 'text-color', '#94a3b8');
      }

      const styleLayers = map.getStyle().layers ?? [];
      const firstLabelId = styleLayers.find((l) => l.type === 'symbol')?.id;
      const beforeInfraId = styleLayers.find((l) => l.id === 'waterway')?.id || firstLabelId;

      try {
        map.setSky({
          'sky-color': MAP_THEME.skyColor,
          'horizon-color': MAP_THEME.horizonColor,
          'sky-horizon-blend': 0.5,
          'horizon-fog-blend': 0.45,
          'fog-color': MAP_THEME.fogColor,
          'fog-ground-blend': 0.25,
        });
      } catch {
        // ignore
      }

      // 1. Optional Switchable Imagery Basemaps (Default is 3D Satellite when basemapMode === 'hybrid')
      map.addSource('satellite-imagery', {
        type: 'raster',
        tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],
        tileSize: 256,
        maxzoom: 18,
        attribution: 'Esri, Maxar, Earthstar Geographics',
      });
      map.addLayer(
        {
          id: 'satellite-imagery-layer',
          type: 'raster',
          source: 'satellite-imagery',
          layout: { visibility: startInSatellite ? 'visible' : 'none' },
          paint: {
            'raster-opacity': 1,
            'raster-brightness-min': 0.06,
            'raster-brightness-max': 1,
            'raster-contrast': 0.18,
            'raster-saturation': 0.35,
          },
        },
        beforeInfraId,
      );

      map.addSource('topo-imagery', {
        type: 'raster',
        tiles: ['https://tile.opentopomap.org/{z}/{x}/{y}.png'],
        tileSize: 256,
        maxzoom: 16,
        attribution: 'OpenTopoMap (CC-BY-SA)',
      });
      map.addLayer(
        {
          id: 'topo-imagery-layer',
          type: 'raster',
          source: 'topo-imagery',
          layout: { visibility: 'none' },
          paint: { 'raster-opacity': 0.85, 'raster-brightness-max': 0.7 },
        },
        firstLabelId,
      );

      // 2. Soft Sculptural Hillshade Relief (bounded cleanly to Uttarakhand Himalayan rectangle)
      map.addSource('uk-hillshade-dem', {
        type: 'raster-dem',
        tiles: ['himvan-dem://{z}/{x}/{y}'],
        encoding: 'terrarium',
        tileSize: 256,
        bounds: [77.2, 28.5, 81.4, 31.8],
        maxzoom: 12,
      });
      map.addLayer(
        {
          id: 'uk-hillshade-layer',
          type: 'hillshade',
          source: 'uk-hillshade-dem',
          paint: {
            'hillshade-exaggeration': MAP_THEME.hillshade.exaggeration,
            'hillshade-shadow-color': MAP_THEME.hillshade.shadow,
            'hillshade-highlight-color': MAP_THEME.hillshade.highlight,
            'hillshade-accent-color': MAP_THEME.hillshade.accent,
            'hillshade-illumination-direction': 315,
            'hillshade-exaggeration-transition': { duration: 250, delay: 0 },
          },
        },
        beforeInfraId,
      );

      // 3. Soft Vignette outside Uttarakhand (keeps neighbor labels faintly readable below label stack)
      map.addSource('uk-outside-mask', { type: 'geojson', data: UTTARAKHAND_OUTSIDE_MASK_FC });
      map.addLayer(
        {
          id: 'uk-outside-veil',
          type: 'fill',
          source: 'uk-outside-mask',
          paint: {
            'fill-color': MAP_THEME.outsideVeilColor,
            'fill-opacity': MAP_THEME.outsideVeilOpacity,
          },
        },
        firstLabelId,
      );

      // Uttarakhand Perimeter: NO solid fill, soft outer emerald glow + crisp thin stroke
      map.addSource('uk-aoi', { type: 'geojson', data: UTTARAKHAND_BOUNDARY_FC });
      map.addLayer({
        id: 'uk-aoi-glow',
        type: 'line',
        source: 'uk-aoi',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': MAP_THEME.boundary.outerGlowColor,
          'line-width': MAP_THEME.boundary.outerGlowWidth,
          'line-opacity': MAP_THEME.boundary.outerGlowOpacity,
          'line-blur': MAP_THEME.boundary.outerGlowBlur,
        },
      });
      map.addLayer({
        id: 'uk-aoi-inner-glow',
        type: 'line',
        source: 'uk-aoi',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': MAP_THEME.boundary.innerGlowColor,
          'line-width': MAP_THEME.boundary.innerGlowWidth,
          'line-opacity': MAP_THEME.boundary.innerGlowOpacity,
          'line-blur': 2,
        },
      });
      map.addLayer({
        id: 'uk-aoi-outline',
        type: 'line',
        source: 'uk-aoi',
        layout: { 'line-join': 'round', 'line-cap': 'round' },
        paint: {
          'line-color': MAP_THEME.boundary.strokeColor,
          'line-width': MAP_THEME.boundary.strokeWidth,
          'line-opacity': MAP_THEME.boundary.strokeOpacity,
        },
      });

      // 4. Subtle Multi-Tier Forest Canopy Belts (low opacity so mountain relief reads through)
      map.addSource('uk-forest-cover', { type: 'geojson', data: UTTARAKHAND_FOREST_COVER_FC });
      map.addLayer(
        {
          id: 'uk-forest-fill',
          type: 'fill',
          source: 'uk-forest-cover',
          paint: {
            'fill-color': [
              'match',
              ['get', 'density'],
              'dense',
              MAP_THEME.forest.dense,
              'medium',
              MAP_THEME.forest.medium,
              MAP_THEME.forest.moderate,
            ],
            'fill-opacity': [
              'match',
              ['get', 'density'],
              'dense',
              MAP_THEME.forest.opacityDense,
              'medium',
              MAP_THEME.forest.opacityMedium,
              MAP_THEME.forest.opacityModerate,
            ],
            'fill-opacity-transition': { duration: 250, delay: 0 },
          },
        },
        beforeInfraId,
      );

      // 5. Muted Transport Roads
      map.addSource('uk-roads', { type: 'geojson', data: UTTARAKHAND_ROADS_FC });
      map.addLayer(
        {
          id: 'uk-roads-line',
          type: 'line',
          source: 'uk-roads',
          paint: {
            'line-color': MAP_THEME.roads.color,
            'line-width': MAP_THEME.roads.width,
            'line-opacity': MAP_THEME.roads.opacity,
          },
        },
        firstLabelId,
      );

      // 6. Layered Glowing Rivers & Streams + Animated Flow Pulse + Curved Labels
      map.addSource('uk-rivers', { type: 'geojson', data: UTTARAKHAND_RIVERS_FC });
      map.addLayer(
        {
          id: 'uk-rivers-glow',
          type: 'line',
          source: 'uk-rivers',
          layout: { 'line-cap': 'round', 'line-join': 'round' },
          paint: {
            'line-color': MAP_THEME.water.glowColor,
            'line-width': ['match', ['get', 'stream_order'], 3, 12, 2, 8, 4.5],
            'line-opacity': MAP_THEME.water.glowOpacity,
            'line-blur': 5,
          },
        },
        firstLabelId,
      );
      map.addLayer(
        {
          id: 'uk-rivers-casing',
          type: 'line',
          source: 'uk-rivers',
          layout: { 'line-cap': 'round', 'line-join': 'round' },
          paint: {
            'line-color': ['match', ['get', 'stream_order'], 3, '#0284c7', 2, '#0369a1', '#1e40af'],
            'line-width': ['match', ['get', 'stream_order'], 3, 4.6, 2, 3.0, 1.8],
            'line-opacity': 0.85,
          },
        },
        firstLabelId,
      );
      map.addLayer(
        {
          id: 'uk-rivers-core',
          type: 'line',
          source: 'uk-rivers',
          layout: { 'line-cap': 'round', 'line-join': 'round' },
          paint: {
            'line-color': [
              'match',
              ['get', 'stream_order'],
              3,
              MAP_THEME.water.coreMajor,
              2,
              MAP_THEME.water.corePrimary,
              MAP_THEME.water.coreTrib,
            ],
            'line-width': ['match', ['get', 'stream_order'], 3, 2.3, 2, 1.5, 0.95],
            'line-opacity': 0.95,
          },
        },
        firstLabelId,
      );
      map.addLayer(
        {
          id: 'uk-rivers-flow',
          type: 'line',
          source: 'uk-rivers',
          layout: { 'line-cap': 'round', 'line-join': 'round' },
          paint: {
            'line-color': MAP_THEME.water.flowPulseColor,
            'line-width': ['match', ['get', 'stream_order'], 3, 1.4, 2, 1.0, 0.65],
            'line-dasharray': [0, 3.5, 2.2, 0],
            'line-opacity': 0.62,
          },
        },
        firstLabelId,
      );
      map.addLayer({
        id: 'uk-rivers-highlight',
        type: 'line',
        source: 'uk-rivers',
        filter: ['==', ['get', 'name'], '__none__'],
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': MAP_THEME.water.highlightColor,
          'line-width': ['match', ['get', 'stream_order'], 3, 5.2, 2, 4.0, 3.2],
          'line-opacity': 0.95,
          'line-blur': 1,
        },
      });
      map.addLayer({
        id: 'uk-rivers-label',
        type: 'symbol',
        source: 'uk-rivers',
        minzoom: 7.4,
        layout: {
          'symbol-placement': 'line',
          'symbol-spacing': 260,
          'text-field': ['get', 'name'],
          'text-font': [...MAP_THEME.fonts.sans],
          'text-size': ['match', ['get', 'stream_order'], 3, 11, 2, 10, 9.5],
          'text-letter-spacing': 0.12,
        },
        paint: {
          'text-color': MAP_THEME.water.labelColor,
          'text-halo-color': MAP_THEME.water.labelHalo,
          'text-halo-width': 1.6,
          'text-opacity': 0.9,
        },
      });

      // 7. Backend Operational GeoJSON Layers
      const emptyFc: GeoJSON.FeatureCollection = { type: 'FeatureCollection', features: [] };
      const addGeo = (id: string) => map.addSource(id, { type: 'geojson', data: emptyFc });
      addGeo('hv-divisions');
      addGeo('hv-protected');
      addGeo('hv-risk');
      addGeo('hv-regen');
      addGeo('hv-disturbances');
      addGeo('hv-fire-spread');
      addGeo('hv-fire-events');
      addGeo('hv-hotspots');
      addGeo('hv-fire-anchors');
      addGeo('hv-risk-radius');
      addGeo('hv-spread-cones');
      addGeo('hv-wind-arrows');
      addGeo('hv-proximity-lines');
      addGeo('hv-cameras');
      addGeo('hv-drones');
      addGeo('hv-measure');

      map.addLayer({
        id: 'hv-divisions-line',
        type: 'line',
        source: 'hv-divisions',
        paint: {
          'line-color': MAP_THEME.forest.divisionStroke,
          'line-width': MAP_THEME.forest.divisionWidth,
          'line-opacity': MAP_THEME.forest.divisionOpacity,
        },
      });
      map.addLayer({
        id: 'hv-protected-fill',
        type: 'fill',
        source: 'hv-protected',
        paint: {
          'fill-color': MAP_THEME.forest.protectedFill,
          'fill-opacity': MAP_THEME.forest.protectedFillOpacity,
        },
      });
      map.addLayer({
        id: 'hv-protected-line',
        type: 'line',
        source: 'hv-protected',
        paint: {
          'line-color': MAP_THEME.forest.protectedStroke,
          'line-width': MAP_THEME.forest.protectedStrokeWidth,
          'line-opacity': MAP_THEME.forest.protectedStrokeOpacity,
        },
      });
      map.addLayer({
        id: 'hv-protected-label',
        type: 'symbol',
        source: 'hv-protected',
        minzoom: 7.5,
        layout: {
          'text-field': ['get', 'name'],
          'text-size': 10.5,
          'text-font': [...MAP_THEME.fonts.sans],
          'text-anchor': 'center',
        },
        paint: {
          'text-color': MAP_THEME.forest.protectedLabelColor,
          'text-halo-color': MAP_THEME.settlements.labelHalo,
          'text-halo-width': 1.6,
          'text-opacity': 0.85,
        },
      });

      map.addLayer({
        id: 'hv-risk-fill',
        type: 'fill',
        source: 'hv-risk',
        layout: { visibility: 'none' },
        paint: {
          'fill-color': ['interpolate', ['linear'], ['coalesce', ['get', 'risk'], 0], 0.2, '#34d399', 0.55, '#fbbf24', 0.85, '#ef4444'],
          'fill-opacity': 0.45,
        },
      });
      map.addLayer({
        id: 'hv-regen-fill',
        type: 'fill',
        source: 'hv-regen',
        paint: {
          'fill-color': ['match', ['get', 'class'], 'recovered', '#34d399', 'recovering', '#10b981', 'stagnant', '#fbbf24', 'degrading', '#ef4444', '#64748b'],
          'fill-opacity': 0.65,
        },
      });
      // Spotlight dimmer when an incident is selected (softens surroundings cleanly)
      map.addSource('hv-spotlight-world', {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: [
            {
              type: 'Feature',
              properties: {},
              geometry: {
                type: 'Polygon',
                coordinates: [[[60, 10], [100, 10], [100, 45], [60, 45], [60, 10]]],
              },
            },
          ],
        },
      });
      map.addLayer({
        id: 'hv-spotlight-dim',
        type: 'fill',
        source: 'hv-spotlight-world',
        paint: {
          'fill-color': '#03060b',
          'fill-opacity': 0,
          'fill-opacity-transition': { duration: 250, delay: 0 },
        },
      });

      map.addLayer({
        id: 'hv-disturbances-fill',
        type: 'fill',
        source: 'hv-disturbances',
        paint: {
          'fill-color': ['match', ['get', 'cause'], 'fire', MAP_THEME.fire.orange, 'landslide', MAP_THEME.disturbance.landslide, MAP_THEME.disturbance.felling],
          'fill-opacity': 0.24,
        },
      });
      map.addLayer({
        id: 'hv-disturbances-outline',
        type: 'line',
        source: 'hv-disturbances',
        paint: {
          'line-color': ['match', ['get', 'cause'], 'fire', MAP_THEME.fire.orange, 'landslide', MAP_THEME.disturbance.landslide, MAP_THEME.disturbance.felling],
          'line-width': 1.1,
          'line-opacity': 0.65,
        },
      });
      map.addLayer({
        id: 'hv-risk-radius-fill',
        type: 'fill',
        source: 'hv-risk-radius',
        paint: {
          'fill-color': MAP_THEME.fire.red,
          'fill-opacity': 0.08,
        },
      });
      map.addLayer({
        id: 'hv-risk-radius-line',
        type: 'line',
        source: 'hv-risk-radius',
        paint: {
          'line-color': MAP_THEME.fire.red,
          'line-width': 1.0,
          'line-dasharray': [2, 2],
          'line-opacity': 0.42,
        },
      });
      map.addLayer({
        id: 'hv-spread-cones-fill',
        type: 'fill',
        source: 'hv-spread-cones',
        paint: {
          'fill-color': MAP_THEME.fire.spreadConeFill,
          'fill-opacity': MAP_THEME.fire.spreadConeOpacity,
        },
      });
      map.addLayer({
        id: 'hv-fire-spread-fill',
        type: 'fill',
        source: 'hv-fire-spread',
        paint: {
          'fill-color': ['match', ['get', 'horizon_h'], 1, MAP_THEME.fire.red, 3, MAP_THEME.fire.orange, 6, MAP_THEME.fire.amber, MAP_THEME.fire.orange],
          'fill-opacity': 0.26,
        },
      });
      map.addLayer({
        id: 'hv-fire-events-fill',
        type: 'fill',
        source: 'hv-fire-events',
        paint: {
          'fill-color': MAP_THEME.fire.orange,
          'fill-opacity': 0.22,
        },
      });
      map.addLayer({
        id: 'hv-fire-events-outline',
        type: 'line',
        source: 'hv-fire-events',
        paint: {
          'line-color': MAP_THEME.fire.amber,
          'line-width': 1.5,
          'line-opacity': 0.8,
        },
      });

      // 8. Human Settlements (Compact glass cluster badges + population-scaled dots + collision-free zoom-tiered labels)
      if (!map.hasImage('hv-cluster-badge')) {
        const w = 52;
        const h = 34;
        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        if (ctx) {
          const r = 14;
          ctx.beginPath();
          ctx.roundRect(3, 3, w - 6, h - 6, r);
          ctx.fillStyle = 'rgba(11, 19, 30, 0.88)';
          ctx.fill();
          ctx.lineWidth = 1.8;
          ctx.strokeStyle = 'rgba(52, 211, 153, 0.5)';
          ctx.stroke();
          const img = ctx.getImageData(0, 0, w, h);
          map.addImage('hv-cluster-badge', { width: w, height: h, data: new Uint8Array(img.data.buffer) }, { pixelRatio: 2 });
        }
      }

      map.addSource('uk-villages', {
        type: 'geojson',
        data: UTTARAKHAND_SETTLEMENTS_FC,
        cluster: true,
        clusterMaxZoom: 9.0,
        clusterRadius: 46,
      });
      map.addLayer({
        id: 'uk-villages-clusters',
        type: 'symbol',
        source: 'uk-villages',
        filter: ['has', 'point_count'],
        layout: {
          'icon-image': 'hv-cluster-badge',
          'icon-size': ['step', ['get', 'point_count'], 0.78, 8, 0.88, 16, 0.98],
          'icon-allow-overlap': false,
          'text-field': '{point_count_abbreviated}',
          'text-font': [...MAP_THEME.fonts.bold],
          'text-size': 10,
          'text-allow-overlap': false,
        },
        paint: {
          'text-color': '#e2e8f0',
        },
      });
      map.addLayer({
        id: 'uk-villages-town-halo',
        type: 'circle',
        source: 'uk-villages',
        filter: ['all', ['!', ['has', 'point_count']], ['==', ['get', 'kind'], 'town']],
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['get', 'population'], 10000, 8, 500000, 14],
          'circle-color': MAP_THEME.settlements.townHaloColor,
          'circle-blur': 0.7,
        },
      });
      map.addLayer({
        id: 'uk-villages-points',
        type: 'circle',
        source: 'uk-villages',
        filter: ['!', ['has', 'point_count']],
        paint: {
          'circle-radius': [
            'interpolate',
            ['linear'],
            ['coalesce', ['get', 'population'], 2000],
            1500, 2.2,
            15000, 3.3,
            100000, 4.4,
            500000, 5.4,
          ],
          'circle-color': ['match', ['get', 'kind'], 'town', MAP_THEME.settlements.dotTown, MAP_THEME.settlements.dotVillage],
          'circle-stroke-color': MAP_THEME.settlements.dotStroke,
          'circle-stroke-width': 1.2,
          'circle-opacity': 0.9,
        },
      });
      map.addLayer({
        id: 'uk-villages-labels',
        type: 'symbol',
        source: 'uk-villages',
        filter: [
          'all',
          ['!', ['has', 'point_count']],
          [
            'any',
            ['>=', ['zoom'], 9.6],
            ['all', ['>=', ['zoom'], 8.6], ['==', ['get', 'kind'], 'town']],
            ['>=', ['coalesce', ['get', 'population'], 0], 45000],
          ],
        ],
        minzoom: 7.4,
        layout: {
          'text-field': ['get', 'name'],
          'text-font': [...MAP_THEME.fonts.sans],
          'text-size': ['match', ['get', 'kind'], 'town', 11, 9.8],
          'text-offset': [0, 0.95],
          'text-anchor': 'top',
          'text-padding': 6,
          'text-allow-overlap': false,
        },
        paint: {
          'text-color': ['match', ['get', 'kind'], 'town', MAP_THEME.settlements.labelTown, MAP_THEME.settlements.labelVillage],
          'text-halo-color': MAP_THEME.settlements.labelHalo,
          'text-halo-width': 1.6,
          'text-opacity': 0.88,
        },
      });

      // 9. Thin Dotted Danger Leader Lines (Fire -> Nearest Settlement; glass-pill callouts render via HTML overlay)
      map.addLayer({
        id: 'hv-proximity-line',
        type: 'line',
        source: 'hv-proximity-lines',
        paint: {
          'line-color': MAP_THEME.fire.proximityLine,
          'line-width': 1.35,
          'line-dasharray': [1.4, 2.2],
          'line-opacity': 0.78,
        },
      });

      // 10. Hero Fire Heatmap (low zoom glow -> crisp deck.gl pulsing cores at higher zoom)
      map.addLayer({
        id: 'hv-fire-heatmap',
        type: 'heatmap',
        source: 'hv-fire-anchors',
        maxzoom: 11.2,
        paint: {
          'heatmap-weight': ['coalesce', ['get', 'weight'], 0.8],
          'heatmap-intensity': ['interpolate', ['linear'], ['zoom'], 6, 1.1, 10, 0.5],
          'heatmap-color': [
            'interpolate',
            ['linear'],
            ['heatmap-density'],
            0, 'rgba(0,0,0,0)',
            0.25, 'rgba(245, 158, 11, 0.25)',
            0.55, 'rgba(255, 90, 31, 0.55)',
            0.85, 'rgba(239, 68, 68, 0.82)',
            1, 'rgba(254, 243, 199, 0.92)',
          ],
          'heatmap-radius': ['interpolate', ['linear'], ['zoom'], 6, 26, 9.5, 18],
          'heatmap-opacity': ['interpolate', ['linear'], ['zoom'], 6.5, 0.8, 9.5, 0.2],
        },
      });
      // Draped animated fire pulse ring, confidence-colored core dot & center spark
      map.addLayer({
        id: 'hv-hotspots-pulse',
        type: 'circle',
        source: 'hv-fire-anchors',
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 13, 13, 24],
          'circle-color': ['coalesce', ['get', 'color'], MAP_THEME.fire.orange],
          'circle-opacity': 0.24,
          'circle-stroke-color': ['coalesce', ['get', 'color'], MAP_THEME.fire.orange],
          'circle-stroke-width': 1.2,
          'circle-stroke-opacity': 0.55,
        },
      });
      map.addLayer({
        id: 'hv-hotspots-circle',
        type: 'circle',
        source: 'hv-fire-anchors',
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 4.6, 13, 8.2],
          'circle-color': ['coalesce', ['get', 'color'], MAP_THEME.fire.orange],
          'circle-stroke-color': MAP_THEME.fire.coreCenter,
          'circle-stroke-width': 1.4,
          'circle-opacity': 0.96,
        },
      });
      map.addLayer({
        id: 'hv-hotspots-raw',
        type: 'circle',
        source: 'hv-hotspots',
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 2.5, 13, 4.5],
          'circle-color': MAP_THEME.fire.amber,
          'circle-stroke-color': MAP_THEME.fire.coreCenter,
          'circle-stroke-width': 0.8,
          'circle-opacity': 0.72,
        },
      });
      map.addLayer({
        id: 'hv-wind-arrow-layer',
        type: 'symbol',
        source: 'hv-wind-arrows',
        minzoom: 8.2,
        layout: {
          'text-field': '➤',
          'text-size': 13,
          'text-rotate': ['get', 'angle_deg'],
          'text-rotation-alignment': 'map',
          'text-allow-overlap': true,
        },
        paint: { 'text-color': MAP_THEME.fire.windArrow, 'text-halo-color': '#060a10', 'text-halo-width': 1.4, 'text-opacity': 0.85 },
      });

      map.addLayer({
        id: 'hv-cameras-circle',
        type: 'circle',
        source: 'hv-cameras',
        paint: { 'circle-radius': 3.5, 'circle-color': '#38bdf8', 'circle-stroke-color': '#06101c', 'circle-stroke-width': 1, 'circle-opacity': 0.78 },
      });
      map.addLayer({
        id: 'hv-drones-circle',
        type: 'circle',
        source: 'hv-drones',
        paint: { 'circle-radius': 3.5, 'circle-color': '#a78bfa', 'circle-stroke-color': '#06101c', 'circle-stroke-width': 1, 'circle-opacity': 0.78 },
      });

      // 11. Measure / Draw overlay
      map.addLayer({
        id: 'hv-measure-fill',
        type: 'fill',
        source: 'hv-measure',
        paint: { 'fill-color': '#34d399', 'fill-opacity': 0.2 },
      });
      map.addLayer({
        id: 'hv-measure-line',
        type: 'line',
        source: 'hv-measure',
        paint: { 'line-color': '#34d399', 'line-width': 2.5, 'line-dasharray': [2, 1.5] },
      });

      // Click & Hover interactions for fires, villages, protected forests, and rivers
      const clickLayer = (layerId: string) => {
        map.on('click', layerId, (e) => {
          const props = e.features?.[0]?.properties;
          const aid = Number(props?.alert_id || props?.id);
          if (Number.isFinite(aid) && aid > 0) {
            setSelectedRiver(null);
            onSelectAlert?.(aid);
          }
        });
        map.on('mouseenter', layerId, () => { map.getCanvas().style.cursor = 'pointer'; });
        map.on('mouseleave', layerId, () => {
          map.getCanvas().style.cursor = '';
          setHoverTooltip(null);
        });
      };
      clickLayer('hv-disturbances-fill');
      clickLayer('hv-fire-events-fill');
      clickLayer('hv-hotspots-circle');

      map.on('mousemove', 'uk-villages-points', (e) => {
        const f = e.features?.[0];
        if (!f) return;
        map.getCanvas().style.cursor = 'pointer';
        const name = String(f.properties?.name || 'Settlement');
        const district = String(f.properties?.district || 'Uttarakhand');
        const pop = Number(f.properties?.population || 0);
        setHoverTooltip({
          x: e.point.x,
          y: e.point.y,
          title: name,
          subtitle: `${district}${pop ? ` · pop ${pop.toLocaleString()}` : ''}`,
        });
      });
      map.on('mouseleave', 'uk-villages-points', () => {
        map.getCanvas().style.cursor = '';
        setHoverTooltip(null);
      });

      map.on('mousemove', 'hv-protected-fill', (e) => {
        const f = e.features?.[0];
        if (!f) return;
        const name = String(f.properties?.name || 'Protected Forest');
        setHoverTooltip({
          x: e.point.x,
          y: e.point.y,
          title: name,
          subtitle: 'Protected Conservation Area',
        });
      });
      map.on('mouseleave', 'hv-protected-fill', () => {
        setHoverTooltip(null);
      });

      for (const rLayer of ['uk-rivers-casing', 'uk-rivers-core', 'uk-rivers-glow']) {
        map.on('click', rLayer, (e) => {
          const f = e.features?.[0];
          if (!f) return;
          const name = String(f.properties?.name || 'River');
          const order = Number(f.properties?.stream_order || 1);
          const lengthKm = Number(f.properties?.lengthKm || 95);
          setSelectedRiver({ name, order, lengthKm });
          if (map.getLayer('uk-rivers-highlight')) {
            map.setFilter('uk-rivers-highlight', ['==', ['get', 'name'], name]);
          }
        });
        map.on('mousemove', rLayer, (e) => {
          const f = e.features?.[0];
          if (!f) return;
          map.getCanvas().style.cursor = 'pointer';
          setHoverTooltip({
            x: e.point.x,
            y: e.point.y,
            title: String(f.properties?.name || 'River'),
            subtitle: `Click to highlight river (~${Number(f.properties?.lengthKm || 95)} km)`,
          });
        });
        map.on('mouseleave', rLayer, () => {
          map.getCanvas().style.cursor = '';
          setHoverTooltip(null);
        });
      }

      setMapReady(true);

      let revealed = false;
      const startIntroFly = () => {
        // Cinematic intro: Globe -> fit Uttarakhand state bounds smoothly at ~37deg pitch
        schedule(() => {
          map.flyTo({
            center: MAP_THEME.defaultCamera.center,
            zoom: MAP_THEME.defaultCamera.zoom,
            pitch: MAP_THEME.defaultCamera.pitch,
            bearing: MAP_THEME.defaultCamera.bearing,
            duration: 2000,
            essential: true,
          });
          schedule(() => {
            map.setProjection({ type: 'mercator' });
            map.setMinZoom(6.4);
            map.setMaxBounds([[76.2, 27.8], [82.3, 32.3]]);
            detachTerrainRef.current = attachTerrain(map, setTerrainStatus);
            setIntroActive(false);
          }, 2050);
        }, startInSatellite ? 120 : 300);
      };

      const revealAndFly = () => {
        if (revealed || disposed) return;
        revealed = true;
        map.off('sourcedata', onSatelliteCheck);
        map.off('idle', onSatelliteCheck);
        setSatelliteCurtain(false);
        startIntroFly();
      };

      const onSatelliteCheck = () => {
        try {
          if (map.isSourceLoaded('satellite-imagery')) {
            revealAndFly();
          }
        } catch {
          // ignore while style/source initializes
        }
      };

      if (startInSatellite) {
        map.on('sourcedata', onSatelliteCheck);
        map.on('idle', onSatelliteCheck);
        onSatelliteCheck();
        // Fallback safety so offline mode never stays veiled
        schedule(revealAndFly, 3000);
      } else {
        revealAndFly();
      }
    });

    return () => {
      disposed = true;
      for (const id of timers) window.clearTimeout(id);
      detachTerrainRef.current?.();
      map.remove();
      mapRef.current = null;
      satelliteStyleRestoreRef.current.clear();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Measure & Draw click listener
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    if (!measureActive && !drawActive) {
      measurePtsRef.current = [];
      const src = map.getSource('hv-measure') as maplibregl.GeoJSONSource | undefined;
      src?.setData({ type: 'FeatureCollection', features: [] });
      onMeasureResult?.(null);
      return;
    }

    const onClick = (e: maplibregl.MapMouseEvent) => {
      const pts = [...measurePtsRef.current, [e.lngLat.lng, e.lngLat.lat] as [number, number]];
      measurePtsRef.current = pts;

      let dist = 0;
      for (let i = 1; i < pts.length; i++) {
        dist += haversineKm(pts[i - 1][1], pts[i - 1][0], pts[i][1], pts[i][0]);
      }

      let areaHa = 0;
      if (pts.length >= 3) {
        // Approximate planar polygon area in ha around Uttarakhand latitude
        const latMid = pts.reduce((a, p) => a + p[1], 0) / pts.length;
        const mLat = 111195;
        const mLon = 111195 * Math.cos((latMid * Math.PI) / 180);
        let sum = 0;
        for (let i = 0; i < pts.length; i++) {
          const [x1, y1] = [pts[i][0] * mLon, pts[i][1] * mLat];
          const [x2, y2] = [pts[(i + 1) % pts.length][0] * mLon, pts[(i + 1) % pts.length][1] * mLat];
          sum += x1 * y2 - x2 * y1;
        }
        areaHa = Math.abs(sum) / 2 / 10000;
      }

      const features: GeoJSON.Feature[] = [];
      if (pts.length >= 2) {
        features.push({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: pts } });
      }
      if (pts.length >= 3) {
        features.push({ type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [[...pts, pts[0]]] } });
      }
      const fc: GeoJSON.FeatureCollection = { type: 'FeatureCollection', features };
      const src = map.getSource('hv-measure') as maplibregl.GeoJSONSource | undefined;
      src?.setData(fc);
      onMeasureResult?.({ distanceKm: Math.round(dist * 100) / 100, areaHa: Math.round(areaHa * 10) / 10, points: pts });
      if (drawActive && pts.length >= 3) onDrawGeoJson?.(fc);
    };

    map.getCanvas().style.cursor = 'crosshair';
    map.on('click', onClick);
    return () => {
      map.off('click', onClick);
      map.getCanvas().style.cursor = '';
    };
  }, [measureActive, drawActive, mapReady, onMeasureResult, onDrawGeoJson]);

  // Timeline-scoped visible alerts (scrubbing timeline reveals alerts chronologically)
  const visibleAlerts = useMemo(() => {
    if (timelineIndex >= 99 || alerts.length <= 1) return alerts;
    const sorted = [...alerts].sort((a, b) => {
      const ta = a.created_at ? new Date(a.created_at).getTime() : 0;
      const tb = b.created_at ? new Date(b.created_at).getTime() : 0;
      return ta - tb;
    });
    const take = Math.max(1, Math.ceil((sorted.length * Math.max(5, timelineIndex)) / 100));
    return sorted.slice(0, take);
  }, [alerts, timelineIndex]);

  // Animated pulsing fire rings + river flow shimmer (skipped in Low Graphics mode)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || lowGraphics) return;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
    let raf = 0;
    let t0 = 0;
    let flowStep = 0;
    const flowSeq: number[][] = [
      [0, 3.5, 2.2, 0],
      [0.9, 3.5, 2.2, 0],
      [1.8, 3.5, 2.2, 0],
      [2.7, 3.5, 2.2, 0],
      [3.6, 3.5, 1.8, 0],
      [4.5, 3.5, 1.0, 0],
    ];
    const pulse = (ts: number) => {
      if (ts - t0 > 95) {
        t0 = ts;
        const phase = (Math.sin(ts / 360) + 1) / 2;
        if (map.getLayer('hv-hotspots-pulse')) {
          map.setPaintProperty('hv-hotspots-pulse', 'circle-radius', 10 + phase * 11);
          map.setPaintProperty('hv-hotspots-pulse', 'circle-opacity', 0.34 - phase * 0.22);
          map.setPaintProperty('hv-hotspots-pulse', 'circle-stroke-opacity', 0.72 - phase * 0.5);
        }
        flowStep = (flowStep + 1) % flowSeq.length;
        if (map.getLayer('uk-rivers-flow')) {
          map.setPaintProperty('uk-rivers-flow', 'line-dasharray', flowSeq[flowStep]);
        }
      }
      raf = window.requestAnimationFrame(pulse);
    };
    raf = window.requestAnimationFrame(pulse);
    return () => window.cancelAnimationFrame(raf);
  }, [mapReady, lowGraphics]);

  // Fetch backend GeoJSON layers
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    let cancelled = false;
    const loadAll = async () => {
      const mapping: Array<[string, string]> = [
        ['divisions', 'hv-divisions'],
        ['protected_areas', 'hv-protected'],
        ['hotspots', 'hv-hotspots'],
        ['fire_events', 'hv-fire-events'],
        ['fire_spread', 'hv-fire-spread'],
        ['risk', 'hv-risk'],
        ['disturbances', 'hv-disturbances'],
        ['regen', 'hv-regen'],
        ['cameras', 'hv-cameras'],
        ['drones', 'hv-drones'],
      ];
      for (const [layerName, srcId] of mapping) {
        try {
          const fc = await api.layer(layerName, token);
          if (cancelled) return;
          if (layerName === 'fire_events') {
            for (const f of fc.features) {
              const eid = Number(f.properties?.id);
              const matchedAlert = alerts.find((a) => a.ref_table === 'fire_events' && a.ref_id === eid);
              if (matchedAlert && f.properties) f.properties.alert_id = matchedAlert.id;
            }
          }
          const src = map.getSource(srcId) as maplibregl.GeoJSONSource | undefined;
          src?.setData({ type: 'FeatureCollection', features: fc.features });
          if (layerName === 'hotspots' && fc.freshness) onLayersData?.(fc.freshness);
        } catch {
          // ignore
        }
      }
    };
    void loadAll();
    const poll = window.setInterval(loadAll, 30000);
    return () => {
      cancelled = true;
      window.clearInterval(poll);
    };
  }, [mapReady, token, alerts, onLayersData]);

  // Recompute Hero Fires, Risk Circles, Spread Cones, Dotted Proximity Lines & Decluttered Callout Anchors
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const fireAnchors: GeoJSON.Feature[] = [];
    const riskRadiusPolys: GeoJSON.Feature[] = [];
    const spreadConePolys: GeoJSON.Feature[] = [];
    const proxLines: GeoJSON.Feature[] = [];
    const windArrows: GeoJSON.Feature[] = [];
    const nextNodes: typeof fireNodesRef.current = [];

    for (const a of visibleAlerts) {
      const isFire = a.type === 'fire';
      if (!isFire && a.priority_score < 78) continue;
      const c = extractCoords(a.geom);
      if (!c) continue;
      const [lon, lat] = c;

      const conf = a.conf_score ?? (a.confidence === 'high' ? 0.9 : 0.65);
      const color = !isFire
        ? MAP_THEME.fire.amber
        : conf >= 0.85
          ? MAP_THEME.fire.red
          : conf >= 0.65
            ? MAP_THEME.fire.orange
            : MAP_THEME.fire.amber;

      fireAnchors.push({
        type: 'Feature',
        properties: { alert_id: a.id, color, weight: isFire ? Math.max(0.75, a.priority_score / 100) : 0.45 },
        geometry: { type: 'Point', coordinates: [lon, lat] },
      });

      const cosLat = Math.cos((lat * Math.PI) / 180);
      const windEndLon = lon + (Math.sin((45 * Math.PI) / 180) * 2.4) / (111.195 * cosLat);
      const windEndLat = lat + (Math.cos((45 * Math.PI) / 180) * 2.4) / 111.195;

      nextNodes.push({
        alert: a,
        lon,
        lat,
        isFire,
        color,
      });

      if (isFire) {
        riskRadiusPolys.push({
          type: 'Feature',
          properties: { alert_id: a.id },
          geometry: circlePolygonGeoJson(lon, lat, proximityRadiusKm),
        });
        spreadConePolys.push({
          type: 'Feature',
          properties: { alert_id: a.id },
          geometry: spreadConeGeoJson(lon, lat, 45, 3.4, 22),
        });
        windArrows.push({
          type: 'Feature',
          properties: { angle_deg: 45 },
          geometry: { type: 'Point', coordinates: [windEndLon, windEndLat] },
        });
      }

      const { settlement, distanceKm } = findNearestSettlement(lat, lon);
      if (distanceKm <= Math.max(proximityRadiusKm, isFire ? 2.5 : proximityRadiusKm)) {
        proxLines.push({
          type: 'Feature',
          properties: { alert_id: a.id, distanceKm },
          geometry: { type: 'LineString', coordinates: [[lon, lat], [settlement.lon, settlement.lat]] },
        });
      }
    }

    fireNodesRef.current = nextNodes;

    (map.getSource('hv-fire-anchors') as maplibregl.GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection', features: fireAnchors });
    (map.getSource('hv-risk-radius') as maplibregl.GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection', features: riskRadiusPolys });
    (map.getSource('hv-spread-cones') as maplibregl.GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection', features: spreadConePolys });
    (map.getSource('hv-proximity-lines') as maplibregl.GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection', features: proxLines });
    (map.getSource('hv-wind-arrows') as maplibregl.GeoJSONSource | undefined)?.setData({ type: 'FeatureCollection', features: windArrows });

    // Decluttered glass-pill HTML callout projection
    const recomputeCallouts = () => {
      const m = mapRef.current;
      if (!m) return;
      const canvas = m.getCanvas();
      const vw = canvas.clientWidth;
      const vh = canvas.clientHeight;
      const zoom = m.getZoom();
      const maxShown = zoom >= 9.6 ? 7 : 3;

      const ranked = [...nextNodes].sort((a, b) => {
        const aBoost = (a.alert.id === hoveredAlertId ? 1000 : 0) + (a.alert.id === selectedAlertId ? 900 : 0) + (a.isFire ? 200 : 0);
        const bBoost = (b.alert.id === hoveredAlertId ? 1000 : 0) + (b.alert.id === selectedAlertId ? 900 : 0) + (b.isFire ? 200 : 0);
        return bBoost + b.alert.priority_score - (aBoost + a.alert.priority_score);
      });

      const placedBoxes: Array<{ l: number; t: number; r: number; b: number }> = [];
      const nextCallouts: typeof calloutCoords = [];
      const boxW = 246;
      const boxH = 44;

      for (const item of ranked) {
        if (nextCallouts.length >= maxShown && item.alert.id !== hoveredAlertId) continue;
        const { settlement, distanceKm } = findNearestSettlement(item.lat, item.lon);
        const pt = m.project([item.lon, item.lat]);
        if (pt.x < 90 || pt.x > vw - 90 || pt.y < 110 || pt.y > vh - 85) continue;

        const left = Math.max(82, Math.min(vw - boxW - 82, pt.x - boxW / 2));
        const top = pt.y - boxH - 22;
        const box = { l: left - 8, t: top - 8, r: left + boxW + 8, b: top + boxH + 16 };
        const collides = placedBoxes.some((p) => !(box.r < p.l || box.l > p.r || box.b < p.t || box.t > p.b));
        if (collides && item.alert.id !== hoveredAlertId) continue;

        placedBoxes.push(box);
        const riskPeople = Math.max(120, Math.round(settlement.population * (distanceKm <= proximityRadiusKm ? 0.35 : 0.12)));
        nextCallouts.push({
          alert: item.alert,
          x: pt.x,
          y: pt.y,
          isFire: item.isFire,
          line1: `${item.isFire ? 'Fire' : 'Alert'} ${distanceKm.toFixed(1)} km from ${settlement.name}`,
          line2: `${riskPeople.toLocaleString()} at risk · ${Math.round(item.alert.priority_score)} score`,
        });
      }
      setCalloutCoords(nextCallouts);
    };

    recomputeCallouts();
    map.on('move', recomputeCallouts);
    map.on('moveend', recomputeCallouts);
    return () => {
      map.off('move', recomputeCallouts);
      map.off('moveend', recomputeCallouts);
    };
  }, [visibleAlerts, proximityRadiusKm, mapReady, hoveredAlertId, selectedAlertId]);

  // Sync Basemap, Visibility, Exaggeration, Day/Night, Low Graphics
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const vis = (b: boolean) => (b ? 'visible' : 'none');
    const setVis = (id: string, b: boolean) => {
      if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', vis(b));
    };
    const rememberPaint = (layerId: string, property: 'line-color' | 'text-color' | 'text-halo-color' | 'text-halo-width') => {
      const key = `${layerId}:${property}`;
      if (satelliteStyleRestoreRef.current.has(key)) return;
      const original = map.getPaintProperty(layerId, property);
      satelliteStyleRestoreRef.current.set(key, () => map.setPaintProperty(layerId, property, original));
    };

    const styleLayers = map.getStyle().layers ?? [];
    const roadLayers = styleLayers.filter((layer) => layer.type === 'line' && layer.id.startsWith('road_'));
    const roadLabelLayers = styleLayers.filter((layer) => layer.id.startsWith('roadname_'));
    const placeLabelIds = ['place_state', 'place_country_1', 'place_country_2', 'place_town', 'place_villages', 'place_hamlet', 'place_suburbs'];
    for (const layer of roadLayers) rememberPaint(layer.id, 'line-color');
    for (const layer of roadLabelLayers) {
      rememberPaint(layer.id, 'text-color');
      rememberPaint(layer.id, 'text-halo-color');
      rememberPaint(layer.id, 'text-halo-width');
    }
    for (const id of placeLabelIds) {
      if (!map.getLayer(id)) continue;
      rememberPaint(id, 'text-halo-color');
      rememberPaint(id, 'text-halo-width');
    }

    const satelliteMode = basemapMode === 'hybrid';
    if (satelliteMode) {
      for (const layer of roadLayers) {
        const casing = layer.id.includes('_case');
        const major = /_(pri|trunk|mot)_/.test(layer.id);
        map.setPaintProperty(
          layer.id,
          'line-color',
          casing ? 'rgba(9, 17, 25, 0.9)' : major ? 'rgba(241, 190, 96, 0.9)' : 'rgba(250, 246, 232, 0.84)',
        );
      }
      for (const layer of roadLabelLayers) {
        map.setPaintProperty(layer.id, 'text-color', '#f8fafc');
        map.setPaintProperty(layer.id, 'text-halo-color', 'rgba(9, 17, 25, 0.94)');
        map.setPaintProperty(layer.id, 'text-halo-width', 1.5);
      }
    } else {
      for (const restore of satelliteStyleRestoreRef.current.values()) restore();
    }

    for (const id of placeLabelIds) {
      if (!map.getLayer(id)) continue;
      map.setPaintProperty(id, 'text-color', satelliteMode ? '#f8fafc' : '#94a3b8');
      map.setPaintProperty(id, 'text-opacity', satelliteMode ? 0.95 : 0.42);
      if (satelliteMode) {
        map.setPaintProperty(id, 'text-halo-color', 'rgba(9, 17, 25, 0.94)');
        map.setPaintProperty(id, 'text-halo-width', 1.5);
      }
    }

    setVis('satellite-imagery-layer', basemapMode === 'hybrid');
    setVis('topo-imagery-layer', basemapMode === 'topo');
    setVis('uk-hillshade-layer', !lowGraphics);
    setVis('uk-rivers-glow', layers.rivers && !lowGraphics);
    setVis('uk-rivers-casing', layers.rivers);
    setVis('uk-rivers-core', layers.rivers);
    setVis('uk-rivers-highlight', layers.rivers);
    setVis('uk-rivers-flow', layers.rivers && !lowGraphics);
    setVis('uk-rivers-label', layers.rivers);
    setVis('uk-forest-fill', layers.forestCover);
    setVis('uk-roads-line', layers.roads);
    setVis('uk-villages-clusters', layers.villages);
    setVis('uk-villages-town-halo', layers.villages);
    setVis('uk-villages-points', layers.villages);
    setVis('uk-villages-labels', layers.villages);

    setVis('hv-divisions-line', layers.divisions);
    setVis('hv-protected-fill', layers.protectedAreas);
    setVis('hv-protected-line', layers.protectedAreas);
    setVis('hv-protected-label', layers.protectedAreas);
    setVis('hv-fire-heatmap', layers.hotspots);
    setVis('hv-hotspots-circle', layers.hotspots);
    setVis('hv-hotspots-raw', layers.hotspots);
    setVis('hv-hotspots-pulse', layers.hotspots && !lowGraphics);
    setVis('hv-risk-radius-fill', layers.hotspots || layers.fireEvents);
    setVis('hv-risk-radius-line', layers.hotspots || layers.fireEvents);
    setVis('hv-spread-cones-fill', layers.fireSpread);
    setVis('hv-fire-events-fill', layers.fireEvents);
    setVis('hv-fire-events-outline', layers.fireEvents);
    setVis('hv-fire-spread-fill', layers.fireSpread);
    setVis('hv-wind-arrow-layer', layers.fireSpread);
    setVis('hv-risk-fill', layers.risk);
    setVis('hv-disturbances-fill', layers.disturbances);
    setVis('hv-disturbances-outline', layers.disturbances);
    setVis('hv-regen-fill', layers.regen);
    setVis('hv-cameras-circle', layers.cameras);
    setVis('hv-drones-circle', layers.drones);
    if (map.getLayer('hv-spotlight-dim')) {
      map.setPaintProperty('hv-spotlight-dim', 'fill-opacity', selectedAlertId !== null ? 0.38 : 0);
    }

    if (map.getLayer('satellite-imagery-layer')) {
      map.setPaintProperty('satellite-imagery-layer', 'raster-brightness-min', dayNight ? 0 : 0.06);
      map.setPaintProperty('satellite-imagery-layer', 'raster-brightness-max', dayNight ? 0.45 : 1);
    }
    if (map.getLayer('topo-imagery-layer')) {
      map.setPaintProperty('topo-imagery-layer', 'raster-brightness-max', dayNight ? 0.5 : 1.0);
    }
    if (!introActive && map.getTerrain()) {
      map.setTerrain({
        source: TERRAIN_SOURCE,
        exaggeration: layers.terrain3d && !lowGraphics ? terrainExaggeration : 0,
      });
    }
    if (lowGraphics) map.setPixelRatio(1);
    else map.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  }, [layers, basemapMode, terrainExaggeration, dayNight, lowGraphics, mapReady, introActive, selectedAlertId]);

  // External flyTo target (smooth 950ms ease)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !flyTarget) return;
    map.flyTo({
      center: [flyTarget.lng, flyTarget.lat],
      zoom: flyTarget.zoom ?? 12.5,
      pitch: flyTarget.pitch ?? (is3D ? MAP_THEME.defaultCamera.pitch : 0),
      bearing: flyTarget.bearing ?? map.getBearing(),
      duration: 1000,
    });
  }, [flyTarget, mapReady, is3D]);

  const toggle2D3D = () => {
    const map = mapRef.current;
    if (!map) return;
    const next = !is3D;
    setIs3D(next);
    map.easeTo({ pitch: next ? MAP_THEME.defaultCamera.pitch : 0, duration: 500 });
  };

  return (
    <div className="relative h-full w-full">
      <div ref={containerRef} className="h-full w-full" aria-label="Uttarakhand 3D Forest & Fire Map" />
      <div
        aria-hidden="true"
        className={`pointer-events-none absolute inset-0 z-[15] flex items-center justify-center bg-[#061117] transition-opacity duration-300 ${
          satelliteCurtain && basemapMode === 'hybrid' ? 'opacity-100' : 'opacity-0'
        }`}
      >
        <div className="flex items-center gap-2.5 rounded-full border border-emerald-400/25 bg-[#081914]/90 px-4 py-2 font-mono text-xs text-emerald-200 shadow-2xl backdrop-blur-xl">
          <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
          Loading 3D Satellite View…
        </div>
      </div>
      {mapReady && layers.wind && !lowGraphics && <WindBar mapRef={mapRef} controls={false} />}

      {/* Decluttered Glass-Pill Alert Callouts anchored via short vertical leader stems */}
      <div className="pointer-events-none fixed inset-0 z-10 overflow-hidden">
        {calloutCoords.map((c) => {
          const isSelected = c.alert.id === selectedAlertId;
          return (
            <div
              key={c.alert.id}
              style={{ transform: `translate3d(${Math.round(c.x)}px, ${Math.round(c.y)}px, 0)` }}
              className="absolute left-0 top-0 -translate-x-1/2 -translate-y-full pb-4"
            >
              <button
                type="button"
                onClick={() => onSelectAlert?.(c.alert.id)}
                onMouseEnter={() => setHoveredAlertId(c.alert.id)}
                onMouseLeave={() => setHoveredAlertId(null)}
                className={`hv-callout-card pointer-events-auto flex min-w-[208px] max-w-[248px] items-center gap-2 rounded-lg border px-2.5 py-1.5 text-left shadow-[0_8px_24px_rgba(0,0,0,0.65)] backdrop-blur-md transition duration-150 ${
                  isSelected
                    ? 'border-red-400/70 border-l-2 border-l-red-400 bg-[#140c10]/90'
                    : c.isFire
                      ? 'border-white/15 border-l-2 border-l-[#ef4444] bg-[#09111c]/85 hover:border-red-400/50'
                      : 'border-white/15 border-l-2 border-l-[#f59e0b] bg-[#09111c]/85 hover:border-amber-400/50'
                }`}
              >
                {c.isFire ? (
                  <Flame className="h-3.5 w-3.5 shrink-0 text-[#ff5a1f]" />
                ) : (
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-[#f59e0b]" />
                )}
                <div className="min-w-0 flex-1 leading-tight">
                  <p className="truncate text-[11px] font-medium text-slate-100">{c.line1}</p>
                  <p className="truncate font-mono text-[10px] text-red-300/90">{c.line2}</p>
                </div>
              </button>
              {/* Short leader stem anchored directly onto marker coordinate */}
              <div className="mx-auto flex flex-col items-center">
                <span className={`h-3.5 w-px ${c.isFire ? 'bg-red-400/75' : 'bg-amber-400/75'}`} />
                <span className={`h-1.5 w-1.5 rounded-full ${c.isFire ? 'bg-red-400' : 'bg-amber-400'}`} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Hover Cursor Tooltip */}
      {hoverTooltip && (
        <div
          style={{ transform: `translate3d(${Math.round(hoverTooltip.x + 12)}px, ${Math.round(hoverTooltip.y - 12)}px, 0)` }}
          className="pointer-events-none fixed left-0 top-0 z-25 rounded-lg border border-white/15 bg-[#08111c]/92 px-2.5 py-1.5 shadow-xl backdrop-blur-md"
        >
          <p className="text-[11px] font-medium text-slate-100">{hoverTooltip.title}</p>
          <p className="font-mono text-[10px] text-emerald-300/85">{hoverTooltip.subtitle}</p>
        </div>
      )}

      {/* Selected River Pill */}
      {selectedRiver && (
        <div className="fixed bottom-16 left-1/2 z-25 flex -translate-x-1/2 items-center gap-2.5 rounded-full border border-sky-400/35 bg-[#07131f]/90 px-3.5 py-1.5 shadow-xl backdrop-blur-xl">
          <Droplets className="h-3.5 w-3.5 text-sky-300" />
          <span className="text-xs font-medium text-sky-100">{selectedRiver.name}</span>
          <span className="font-mono text-[11px] text-sky-300/90">
            Order {selectedRiver.order} · ~{selectedRiver.lengthKm} km in UK
          </span>
          <button
            type="button"
            aria-label="Clear river highlight"
            onClick={() => {
              setSelectedRiver(null);
              if (mapRef.current?.getLayer('uk-rivers-highlight')) {
                mapRef.current.setFilter('uk-rivers-highlight', ['==', ['get', 'name'], '__none__']);
              }
            }}
            className="rounded-full p-0.5 text-sky-200/70 hover:bg-sky-400/20 hover:text-white"
          >
            <X className="h-3 w-3" />
          </button>
        </div>
      )}

      {/* Collapsible Compact Legend (Bottom-Left on Desktop, closed by default) */}
      <div className="fixed bottom-3.5 left-3.5 z-20 hidden md:block">
        {legendOpen && (
          <div className="mb-2 w-52 rounded-2xl border border-emerald-400/20 bg-[#07111a]/90 p-3 text-[11px] text-slate-200 shadow-2xl backdrop-blur-xl">
            <div className="mb-2 flex items-center justify-between border-b border-white/10 pb-1.5">
              <span className="font-semibold tracking-wide text-emerald-200">Map Legend</span>
              <button
                type="button"
                onClick={() => setLegendOpen(false)}
                aria-label="Close legend"
                className="rounded p-0.5 text-slate-400 hover:text-white"
              >
                <X className="h-3 w-3" />
              </button>
            </div>
            <ul className="space-y-1.5 text-[10.5px]">
              <li className="flex items-center gap-2">
                <span className="h-0.5 w-4 rounded bg-[#34d399]" /> Uttarakhand Border
              </li>
              <li className="flex items-center gap-2">
                <span className="h-2.5 w-4 rounded-sm bg-[#0c3b29] ring-1 ring-emerald-400/40" /> Dense / Pine Canopy
              </li>
              <li className="flex items-center gap-2">
                <span className="h-0.5 w-4 rounded bg-[#38bdf8]" /> Rivers (by stream order)
              </li>
              <li className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-[#e2e8f0]" /> Towns &amp; Villages
              </li>
              <li className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-[#ff5a1f] ring-2 ring-[#ef4444]/40" /> Fires (Amber→Red)
              </li>
              <li className="flex items-center gap-2">
                <span className="h-2.5 w-4 rounded-sm border border-dashed border-red-400/70 bg-red-500/15" /> 2 km Buffer &amp; Spread
              </li>
            </ul>
          </div>
        )}
        <button
          type="button"
          onClick={() => setLegendOpen((v) => !v)}
          className="flex items-center gap-1.5 rounded-full border border-emerald-400/20 bg-[#07130e]/80 px-3 py-1.5 font-mono text-[10px] text-emerald-200 shadow-lg backdrop-blur-xl transition hover:border-emerald-400/45"
        >
          <Layers className="h-3 w-3" /> Legend
        </button>
      </div>

      {/* Compact Bottom-Right Navigation Controls (Compass + 2D/3D + Zoom) */}
      <div className="glass-panel fixed bottom-3.5 right-3.5 z-20 flex items-center gap-1 rounded-2xl border border-emerald-400/20 bg-[#07130e]/80 p-1 font-mono text-[10px] shadow-[0_8px_28px_rgba(0,0,0,0.45)] backdrop-blur-xl max-md:bottom-auto max-md:right-3 max-md:top-16 max-md:flex-col">
        <button
          type="button"
          title="Reset North"
          aria-label="Reset compass north"
          onClick={() => mapRef.current?.easeTo({ bearing: 0, duration: 400 })}
          className="rounded-lg p-1.5 text-emerald-200 hover:bg-white/10"
        >
          <Compass className="h-3.5 w-3.5" style={{ transform: `rotate(${-bearing}deg)` }} />
        </button>
        <button
          type="button"
          onClick={toggle2D3D}
          className="rounded-lg px-2 py-1 text-emerald-200 hover:bg-white/10"
        >
          {is3D ? '3D' : '2D'}
        </button>
        <button
          type="button"
          aria-label="Zoom in"
          onClick={() => mapRef.current?.zoomIn({ duration: 250 })}
          className="rounded-lg p-1.5 text-slate-200 hover:bg-white/10"
        >
          <Plus className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          aria-label="Zoom out"
          onClick={() => mapRef.current?.zoomOut({ duration: 250 })}
          className="rounded-lg p-1.5 text-slate-200 hover:bg-white/10"
        >
          <Minus className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}
