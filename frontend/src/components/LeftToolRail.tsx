'use client';

import { AnimatePresence, motion } from 'framer-motion';
import {
  Clock,
  Compass,
  Filter,
  Flame,
  History,
  Layers,
  Map as MapIcon,
  Pencil,
  Ruler,
  SlidersHorizontal,
  Trash2,
  X,
} from 'lucide-react';
import {
  useHimVanStore,
  type BasemapMode,
  type LayerState,
  type LeftFlyout,
} from '@/lib/store';

export interface RegionPreset {
  id: string;
  label: string;
  subtitle: string;
  lng: number;
  lat: number;
  zoom: number;
  pitch: number;
  bearing: number;
}

export const UTTARAKHAND_REGIONS: RegionPreset[] = [
  { id: 'statewide', label: 'Statewide', subtitle: 'Entire Uttarakhand Relief', lng: 79.05, lat: 30.08, zoom: 7.75, pitch: 37, bearing: -8 },
  { id: 'pauri-almora', label: 'Pauri–Almora', subtitle: 'Chir Pine Mid-Hills', lng: 79.1, lat: 29.85, zoom: 9.8, pitch: 40, bearing: 10 },
  { id: 'rajaji-dehradun', label: 'Rajaji–Dehradun', subtitle: 'Doon Valley & Sal Belt', lng: 78.15, lat: 30.12, zoom: 10.6, pitch: 38, bearing: -14 },
  { id: 'corbett', label: 'Corbett', subtitle: 'Tiger Reserve & Ramganga', lng: 78.88, lat: 29.55, zoom: 10.8, pitch: 38, bearing: 6 },
  { id: 'nainital', label: 'Nainital', subtitle: 'Kumaon Lakes & Oak Ridge', lng: 79.45, lat: 29.39, zoom: 11.4, pitch: 42, bearing: -18 },
  { id: 'nanda-devi', label: 'Nanda Devi', subtitle: 'High Alpine Peaks', lng: 79.85, lat: 30.48, zoom: 10.2, pitch: 44, bearing: 14 },
];

const LEFT_TOOLS: Array<{ id: Exclude<LeftFlyout, null>; label: string; shortcut?: string; icon: typeof Layers }> = [
  { id: 'layers', label: 'Layers', shortcut: 'L', icon: Layers },
  { id: 'basemap', label: 'Basemap', icon: MapIcon },
  { id: 'regions', label: 'Regions', icon: Compass },
  { id: 'measure', label: 'Measure', icon: Ruler },
  { id: 'draw', label: 'Draw', icon: Pencil },
  { id: 'filters', label: 'Filters', icon: Filter },
  { id: 'history', label: 'Time / History', icon: History },
  { id: 'risk', label: 'Fire Risk Forecast', icon: Flame },
];

const LAYER_LABELS: Array<{ key: keyof LayerState; label: string; color: string }> = [
  { key: 'hotspots', label: 'Active Fire Hotspots', color: '#ff5a1f' },
  { key: 'fireEvents', label: 'Fire Perimeters', color: '#f97316' },
  { key: 'fireSpread', label: 'Spread Forecast Cone', color: '#fb923c' },
  { key: 'rivers', label: 'Rivers & Streams', color: '#38bdf8' },
  { key: 'forestCover', label: 'Forest Cover Belt', color: '#10b981' },
  { key: 'protectedAreas', label: 'Protected Areas', color: '#34d399' },
  { key: 'divisions', label: 'Forest Divisions', color: '#22d3ee' },
  { key: 'villages', label: 'Towns & Villages', color: '#e2e8f0' },
  { key: 'roads', label: 'Roads & Highways', color: '#94a3b8' },
  { key: 'wind', label: 'Wind Arrows', color: '#7dd3fc' },
  { key: 'drones', label: 'Drone Patrols', color: '#c084fc' },
  { key: 'cameras', label: 'Watchtowers / Cams', color: '#60a5fa' },
  { key: 'disturbances', label: 'Felling / Degradation', color: '#f59e0b' },
  { key: 'regen', label: 'Regeneration Sites', color: '#4ade80' },
  { key: 'risk', label: 'Fire Risk Heat Grid', color: '#ef4444' },
];

interface LeftToolRailProps {
  onFlyToRegion: (region: RegionPreset) => void;
  measureResult: { distanceKm: number; areaHa: number; points: number[][] } | null;
  drawnFeatureCount: number;
  onExportDrawn: () => void;
  onClearTools: () => void;
}

export default function LeftToolRail({
  onFlyToRegion,
  measureResult,
  drawnFeatureCount,
  onExportDrawn,
  onClearTools,
}: LeftToolRailProps) {
  const {
    activeLeftFlyout,
    toggleLeftFlyout,
    setActiveLeftFlyout,
    layers,
    toggleLayer,
    terrainExaggeration,
    setTerrainExaggeration,
    basemapMode,
    setBasemapMode,
    measureActive,
    setMeasureActive,
    drawActive,
    setDrawActive,
    alertTypeFilter,
    setAlertTypeFilter,
    minScoreFilter,
    setMinScoreFilter,
    proximityRadiusKm,
    setProximityRadiusKm,
    riskHorizon,
    setRiskHorizon,
    timelineIndex,
    setTimelineIndex,
  } = useHimVanStore();

  const handleToolClick = (id: Exclude<LeftFlyout, null>) => {
    toggleLeftFlyout(id);
    if (id === 'measure') {
      const opening = activeLeftFlyout !== 'measure';
      setMeasureActive(opening);
      if (opening) setDrawActive(false);
    } else if (id === 'draw') {
      const opening = activeLeftFlyout !== 'draw';
      setDrawActive(opening);
      if (opening) setMeasureActive(false);
    } else {
      setMeasureActive(false);
      setDrawActive(false);
    }
  };

  return (
    <>
      {/* Desktop slim vertical rail (~54px) */}
      <nav
        aria-label="Map tools"
        className="fixed left-3.5 top-1/2 z-30 hidden -translate-y-1/2 flex-col gap-1 rounded-2xl border border-emerald-400/20 bg-[#07130e]/80 p-1.5 shadow-[0_12px_40px_rgba(0,0,0,0.55)] backdrop-blur-xl md:flex"
      >
        {LEFT_TOOLS.map((tool) => {
          const Icon = tool.icon;
          const active = activeLeftFlyout === tool.id;
          return (
            <div key={tool.id} className="group relative">
              <button
                type="button"
                onClick={() => handleToolClick(tool.id)}
                aria-label={tool.label}
                aria-pressed={active}
                className={`flex h-10 w-10 items-center justify-center rounded-xl transition duration-150 ${
                  active
                    ? 'bg-emerald-400 text-black shadow-[0_0_16px_rgba(52,211,153,0.45)]'
                    : 'text-emerald-100/75 hover:bg-emerald-500/15 hover:text-emerald-100'
                }`}
              >
                <Icon className="h-[18px] w-[18px]" />
              </button>
              {/* Hover tooltip */}
              <div className="pointer-events-none absolute left-[calc(100%+10px)] top-1/2 -translate-y-1/2 whitespace-nowrap rounded-lg border border-emerald-400/20 bg-[#06100c]/95 px-2.5 py-1 text-[11px] font-medium text-emerald-100 opacity-0 shadow-xl transition duration-150 group-hover:opacity-100">
                {tool.label}
                {tool.shortcut && (
                  <span className="ml-1.5 rounded bg-emerald-500/20 px-1 font-mono text-[10px] text-emerald-300">
                    {tool.shortcut}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </nav>

      {/* Single open flyout beside the rail (auto-switches cleanly, never >1 open) */}
      <AnimatePresence>
        {activeLeftFlyout && (
          <motion.section
            key={activeLeftFlyout}
            initial={{ opacity: 0, x: -12 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -10 }}
            transition={{ duration: 0.18 }}
            className="fixed bottom-[118px] left-3 right-3 z-35 mx-auto max-h-[52dvh] w-[min(310px,calc(100vw-24px))] overflow-y-auto rounded-2xl border border-emerald-400/25 bg-[#07130e]/92 p-4 shadow-[0_20px_60px_rgba(0,0,0,0.72)] backdrop-blur-xl md:bottom-auto md:left-[76px] md:right-auto md:top-1/2 md:mx-0 md:max-h-[calc(100dvh-148px)] md:-translate-y-1/2"
          >
            <div className="mb-3 flex items-center justify-between border-b border-emerald-400/15 pb-2.5">
              <span className="text-xs font-semibold uppercase tracking-wider text-emerald-200">
                {LEFT_TOOLS.find((t) => t.id === activeLeftFlyout)?.label}
              </span>
              <button
                type="button"
                onClick={() => {
                  setActiveLeftFlyout(null);
                  setMeasureActive(false);
                  setDrawActive(false);
                }}
                aria-label="Close panel"
                className="rounded-lg p-1 text-emerald-200/60 hover:bg-emerald-500/15 hover:text-white"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>

            {activeLeftFlyout === 'layers' && (
              <div className="space-y-3">
                {/* Terrain exaggeration 1x-3x */}
                <div className="rounded-xl border border-emerald-400/15 bg-[#0b1d15]/80 p-2.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-emerald-100">3D Terrain Relief</span>
                    <span className="font-mono text-emerald-300">{terrainExaggeration.toFixed(1)}×</span>
                  </div>
                  <input
                    type="range"
                    min={1}
                    max={3}
                    step={0.1}
                    value={terrainExaggeration}
                    onChange={(e) => setTerrainExaggeration(Number(e.target.value))}
                    className="mt-2 h-1.5 w-full accent-emerald-400"
                  />
                </div>

                <div className="space-y-1">
                  {LAYER_LABELS.map((item) => {
                    const checked = layers[item.key];
                    return (
                      <label
                        key={item.key}
                        className="flex cursor-pointer items-center justify-between rounded-xl px-2 py-1.5 text-xs text-emerald-100/85 transition hover:bg-emerald-500/10"
                      >
                        <span className="flex items-center gap-2">
                          <span
                            className="h-2 w-2 rounded-full"
                            style={{ backgroundColor: item.color }}
                          />
                          {item.label}
                        </span>
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleLayer(item.key)}
                          className="h-3.5 w-3.5 accent-emerald-400"
                        />
                      </label>
                    );
                  })}
                </div>
              </div>
            )}

            {activeLeftFlyout === 'basemap' && (
              <div className="space-y-2">
                {(
                  [
                    { id: 'tactical', title: 'Dark Command', desc: 'Calm blue-grey cartographic + soft relief' },
                    { id: 'hybrid', title: '3D Satellite', desc: 'Esri imagery + clear roads, labels & DEM terrain' },
                    { id: 'topo', title: '3D Topo', desc: 'OpenTopo elevation contours + relief' },
                  ] as Array<{ id: BasemapMode; title: string; desc: string }>
                ).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setBasemapMode(opt.id)}
                    className={`w-full rounded-xl border p-2.5 text-left transition ${
                      basemapMode === opt.id
                        ? 'border-emerald-400/55 bg-emerald-500/15 text-white'
                        : 'border-emerald-400/15 bg-[#0b1d15]/60 text-emerald-100/80 hover:border-emerald-400/35'
                    }`}
                  >
                    <p className="text-xs font-semibold">{opt.title}</p>
                    <p className="text-[11px] text-emerald-200/60">{opt.desc}</p>
                  </button>
                ))}
              </div>
            )}

            {activeLeftFlyout === 'regions' && (
              <div className="space-y-1.5">
                {UTTARAKHAND_REGIONS.map((region) => (
                  <button
                    key={region.id}
                    type="button"
                    onClick={() => {
                      onFlyToRegion(region);
                      setActiveLeftFlyout(null);
                    }}
                    className="flex w-full items-center justify-between rounded-xl border border-emerald-400/15 bg-[#0b1d15]/60 px-3 py-2 text-left transition hover:border-emerald-400/45 hover:bg-emerald-500/15"
                  >
                    <div>
                      <p className="text-xs font-semibold text-white">{region.label}</p>
                      <p className="text-[11px] text-emerald-200/60">{region.subtitle}</p>
                    </div>
                    <Compass className="h-3.5 w-3.5 text-emerald-300" />
                  </button>
                ))}
              </div>
            )}

            {activeLeftFlyout === 'measure' && (
              <div className="space-y-3 text-xs">
                <p className="text-emerald-100/80">
                  Click points directly on the 3D terrain to measure fireline length and enclosed perimeter area.
                </p>
                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded-xl border border-emerald-400/15 bg-[#0b1d15]/80 p-2.5">
                    <p className="text-[10px] uppercase text-emerald-200/55">Distance</p>
                    <p className="mt-0.5 font-mono text-sm font-semibold text-emerald-200">
                      {measureResult ? `${measureResult.distanceKm.toFixed(2)} km` : '0.00 km'}
                    </p>
                  </div>
                  <div className="rounded-xl border border-emerald-400/15 bg-[#0b1d15]/80 p-2.5">
                    <p className="text-[10px] uppercase text-emerald-200/55">Est. Area</p>
                    <p className="mt-0.5 font-mono text-sm font-semibold text-emerald-200">
                      {measureResult ? `${measureResult.areaHa.toFixed(1)} ha` : '0.0 ha'}
                    </p>
                  </div>
                </div>
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[11px] text-emerald-300">
                    {measureActive ? 'Cursor: Measuring' : 'Paused'}
                  </span>
                  <button
                    type="button"
                    onClick={onClearTools}
                    className="flex items-center gap-1 rounded-lg border border-emerald-400/20 px-2.5 py-1 text-[11px] text-emerald-200 hover:bg-emerald-500/15"
                  >
                    <Trash2 className="h-3 w-3" /> Clear
                  </button>
                </div>
              </div>
            )}

            {activeLeftFlyout === 'draw' && (
              <div className="space-y-3 text-xs">
                <p className="text-emerald-100/80">
                  Click on the map to place containment markers or control-line vertices ({drawnFeatureCount} plotted).
                </p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setDrawActive(!drawActive)}
                    className={`flex-1 rounded-xl px-3 py-2 text-xs font-semibold ${
                      drawActive ? 'bg-emerald-400 text-black' : 'border border-emerald-400/30 text-emerald-100'
                    }`}
                  >
                    {drawActive ? 'Drawing Active' : 'Resume Draw'}
                  </button>
                  <button
                    type="button"
                    onClick={onExportDrawn}
                    disabled={drawnFeatureCount === 0}
                    className="rounded-xl border border-emerald-400/25 px-3 py-2 text-xs text-emerald-200 hover:bg-emerald-500/15 disabled:opacity-40"
                  >
                    GeoJSON
                  </button>
                </div>
              </div>
            )}

            {activeLeftFlyout === 'filters' && (
              <div className="space-y-3 text-xs">
                <div>
                  <p className="mb-1.5 flex items-center gap-1 text-[11px] font-medium text-emerald-200/75">
                    <SlidersHorizontal className="h-3 w-3" /> Alert Category
                  </p>
                  <div className="grid grid-cols-2 gap-1.5">
                    {[
                      { id: 'all', label: 'All Signals' },
                      { id: 'fire', label: 'Active Fires' },
                      { id: 'felling', label: 'Felling' },
                      { id: 'regen', label: 'Regen' },
                    ].map((opt) => (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() => setAlertTypeFilter(opt.id)}
                        className={`rounded-xl px-2.5 py-1.5 text-left text-xs transition ${
                          alertTypeFilter === opt.id
                            ? 'bg-emerald-400 font-semibold text-black'
                            : 'border border-emerald-400/15 bg-[#0b1d15]/60 text-emerald-100'
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl border border-emerald-400/15 bg-[#0b1d15]/70 p-2.5">
                  <div className="flex justify-between">
                    <span>Min Priority Score</span>
                    <span className="font-mono text-emerald-300">{minScoreFilter}</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={95}
                    step={5}
                    value={minScoreFilter}
                    onChange={(e) => setMinScoreFilter(Number(e.target.value))}
                    className="mt-1.5 h-1.5 w-full accent-emerald-400"
                  />
                </div>

                <div className="rounded-xl border border-emerald-400/15 bg-[#0b1d15]/70 p-2.5">
                  <div className="flex justify-between">
                    <span>Village Proximity Buffer</span>
                    <span className="font-mono text-emerald-300">{proximityRadiusKm.toFixed(1)} km</span>
                  </div>
                  <input
                    type="range"
                    min={0.5}
                    max={5}
                    step={0.5}
                    value={proximityRadiusKm}
                    onChange={(e) => setProximityRadiusKm(Number(e.target.value))}
                    className="mt-1.5 h-1.5 w-full accent-[#ff5a1f]"
                  />
                </div>
              </div>
            )}

            {activeLeftFlyout === 'history' && (
              <div className="space-y-3 text-xs">
                <p className="text-emerald-100/80">
                  Replay historical VIIRS hotspots, spread trajectories, and pre/post-event Sentinel-2 composites.
                </p>
                <div className="rounded-xl border border-emerald-400/15 bg-[#0b1d15]/80 p-3">
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-emerald-200">
                      <Clock className="h-3.5 w-3.5" /> Frame Window
                    </span>
                    <span className="font-mono text-emerald-300">
                      {timelineIndex === 100 ? 'LIVE NOW' : `-${Math.round((100 - timelineIndex) * 0.72)}h`}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={timelineIndex}
                    onChange={(e) => setTimelineIndex(Number(e.target.value))}
                    className="mt-2 h-1.5 w-full accent-emerald-400"
                  />
                </div>
              </div>
            )}

            {activeLeftFlyout === 'risk' && (
              <div className="space-y-3 text-xs">
                <p className="text-emerald-100/80">
                  Dryness, slope aspect, and chir-pine fuel load forecast across Uttarakhand divisions.
                </p>
                <div className="grid grid-cols-3 gap-1.5">
                  {([1, 2, 3] as const).map((h) => (
                    <button
                      key={h}
                      type="button"
                      onClick={() => {
                        setRiskHorizon(h);
                        if (!layers.risk) toggleLayer('risk');
                      }}
                      className={`rounded-xl py-2 font-mono text-xs transition ${
                        riskHorizon === h
                          ? 'bg-[#ff5a1f] font-semibold text-white'
                          : 'border border-emerald-400/20 bg-[#0b1d15]/70 text-emerald-100'
                      }`}
                    >
                      +{h} Day{h > 1 ? 's' : ''}
                    </button>
                  ))}
                </div>
                <label className="flex cursor-pointer items-center justify-between rounded-xl border border-emerald-400/15 bg-[#0b1d15]/60 px-3 py-2">
                  <span>Show Risk Heat Grid</span>
                  <input
                    type="checkbox"
                    checked={layers.risk}
                    onChange={() => toggleLayer('risk')}
                    className="h-3.5 w-3.5 accent-[#ff5a1f]"
                  />
                </label>
              </div>
            )}
          </motion.section>
        )}
      </AnimatePresence>
    </>
  );
}
