'use client';

import { create } from 'zustand';
import type { Lang } from './i18n';

export type BasemapMode = 'hybrid' | 'topo' | 'tactical';
export type LeftFlyout = 'layers' | 'basemap' | 'regions' | 'measure' | 'draw' | 'filters' | 'history' | 'risk' | null;
export type RightPanel = 'alerts' | 'settings' | 'profile' | 'export' | null;

export interface LayerState {
  rivers: boolean;
  forestCover: boolean;
  protectedAreas: boolean;
  divisions: boolean;
  villages: boolean;
  roads: boolean;
  hotspots: boolean;
  fireEvents: boolean;
  fireSpread: boolean;
  risk: boolean;
  disturbances: boolean;
  regen: boolean;
  wind: boolean;
  drones: boolean;
  cameras: boolean;
  terrain3d: boolean;
}

export interface UserProfile {
  id: number;
  name: string;
  role: string;
  division_id: number | null;
  email: string;
  language: string;
}

interface HimVanStore {
  lang: Lang;
  setLang: (lang: Lang) => void;
  toggleLang: () => void;

  basemapMode: BasemapMode;
  setBasemapMode: (m: BasemapMode) => void;

  token: string | null;
  user: UserProfile | null;
  setAuth: (token: string | null, user: UserProfile | null) => void;

  layers: LayerState;
  toggleLayer: (key: keyof LayerState) => void;
  terrainExaggeration: number;
  setTerrainExaggeration: (v: number) => void;

  proximityRadiusKm: number;
  setProximityRadiusKm: (km: number) => void;

  alertTypeFilter: string;
  setAlertTypeFilter: (f: string) => void;
  minScoreFilter: number;
  setMinScoreFilter: (s: number) => void;

  riskHorizon: 1 | 2 | 3;
  setRiskHorizon: (h: 1 | 2 | 3) => void;

  dayNight: boolean;
  setDayNight: (v: boolean) => void;
  lowGraphics: boolean;
  setLowGraphics: (v: boolean) => void;

  activeLeftFlyout: LeftFlyout;
  setActiveLeftFlyout: (f: LeftFlyout) => void;
  toggleLeftFlyout: (f: Exclude<LeftFlyout, null>) => void;

  activeRightPanel: RightPanel;
  setActiveRightPanel: (p: RightPanel) => void;
  toggleRightPanel: (p: Exclude<RightPanel, null>) => void;

  closeAllPanels: () => void;

  measureActive: boolean;
  setMeasureActive: (v: boolean) => void;
  drawActive: boolean;
  setDrawActive: (v: boolean) => void;

  selectedAlertId: number | null;
  setSelectedAlertId: (id: number | null) => void;

  scrubberCollapsed: boolean;
  setScrubberCollapsed: (v: boolean) => void;
  timelineIndex: number;
  setTimelineIndex: (idx: number) => void;
  timelinePlaying: boolean;
  setTimelinePlaying: (playing: boolean) => void;
  timelineSpeed: 1 | 2 | 4;
  setTimelineSpeed: (speed: 1 | 2 | 4) => void;
}

export const useHimVanStore = create<HimVanStore>((set) => ({
  lang: 'en',
  setLang: (lang) => set({ lang }),
  toggleLang: () => set((s) => ({ lang: s.lang === 'en' ? 'hi' : 'en' })),

  basemapMode: 'tactical',
  setBasemapMode: (basemapMode) => set({ basemapMode }),

  token: null,
  user: null,
  setAuth: (token, user) => {
    if (typeof window !== 'undefined') {
      if (token) localStorage.setItem('himvan.token', token);
      else localStorage.removeItem('himvan.token');
    }
    set({ token, user });
  },

  layers: {
    rivers: true,
    forestCover: true,
    protectedAreas: true,
    divisions: true,
    villages: true,
    roads: true,
    hotspots: true,
    fireEvents: true,
    fireSpread: true,
    risk: false,
    disturbances: true,
    regen: true,
    wind: false,
    drones: true,
    cameras: true,
    terrain3d: true,
  },
  toggleLayer: (key) =>
    set((s) => ({ layers: { ...s.layers, [key]: !s.layers[key] } })),

  terrainExaggeration: 1.25,
  setTerrainExaggeration: (v) => set({ terrainExaggeration: Math.max(1.0, Math.min(3.0, v)) }),

  proximityRadiusKm: 2.0,
  setProximityRadiusKm: (proximityRadiusKm) => set({ proximityRadiusKm }),

  alertTypeFilter: 'all',
  setAlertTypeFilter: (alertTypeFilter) => set({ alertTypeFilter }),
  minScoreFilter: 0,
  setMinScoreFilter: (minScoreFilter) => set({ minScoreFilter }),

  riskHorizon: 1,
  setRiskHorizon: (riskHorizon) => set({ riskHorizon }),

  dayNight: false,
  setDayNight: (dayNight) => set({ dayNight }),
  lowGraphics: false,
  setLowGraphics: (lowGraphics) => set({ lowGraphics }),

  activeLeftFlyout: null,
  setActiveLeftFlyout: (f) =>
    set((s) => ({
      activeLeftFlyout: f,
      activeRightPanel: f ? null : s.activeRightPanel,
      selectedAlertId: f ? null : s.selectedAlertId,
    })),
  toggleLeftFlyout: (f) =>
    set((s) => {
      const next = s.activeLeftFlyout === f ? null : f;
      return {
        activeLeftFlyout: next,
        activeRightPanel: null,
        selectedAlertId: next ? null : s.selectedAlertId,
      };
    }),

  activeRightPanel: null,
  setActiveRightPanel: (p) =>
    set((s) => ({
      activeRightPanel: p,
      activeLeftFlyout: p ? null : s.activeLeftFlyout,
      selectedAlertId: p ? null : s.selectedAlertId,
    })),
  toggleRightPanel: (p) =>
    set((s) => {
      const next = s.activeRightPanel === p ? null : p;
      return {
        activeRightPanel: next,
        activeLeftFlyout: null,
        selectedAlertId: next ? null : s.selectedAlertId,
      };
    }),

  closeAllPanels: () =>
    set({
      activeLeftFlyout: null,
      activeRightPanel: null,
      selectedAlertId: null,
      measureActive: false,
      drawActive: false,
    }),

  measureActive: false,
  setMeasureActive: (measureActive) => set({ measureActive, drawActive: false }),
  drawActive: false,
  setDrawActive: (drawActive) => set({ drawActive, measureActive: false }),

  selectedAlertId: null,
  setSelectedAlertId: (selectedAlertId) => set({ selectedAlertId }),

  scrubberCollapsed: false,
  setScrubberCollapsed: (scrubberCollapsed) => set({ scrubberCollapsed }),
  timelineIndex: 100,
  setTimelineIndex: (timelineIndex) => set({ timelineIndex }),
  timelinePlaying: false,
  setTimelinePlaying: (timelinePlaying) => set({ timelinePlaying }),
  timelineSpeed: 1,
  setTimelineSpeed: (timelineSpeed) => set({ timelineSpeed }),
}));
