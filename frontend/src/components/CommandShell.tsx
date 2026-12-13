'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { BellRing, Compass, Flame, Layers, Map as MapIcon, Settings, User } from 'lucide-react';
import HimVanGlobe from '@/components/HimVanGlobe';
import GlobalSearchBar from '@/components/GlobalSearchBar';
import LeftToolRail, { type RegionPreset } from '@/components/LeftToolRail';
import RightToolRail from '@/components/RightToolRail';
import TimeScrubber from '@/components/TimeScrubber';
import FloatingSelectionCard from '@/components/FloatingSelectionCard';
import DispatchConfirmModal from '@/components/DispatchConfirmModal';
import AlertInspector from '@/components/AlertInspector';
import { api, type AlertItem } from '@/lib/api';
import { extractCoords } from '@/data/uttarakhand';
import { useHimVanStore } from '@/lib/store';

function downloadTextFile(filename: string, mime: string, text: string) {
  const blob = new Blob([text], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export default function CommandShell() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const {
    token,
    user,
    alertTypeFilter,
    minScoreFilter,
    selectedAlertId,
    setSelectedAlertId,
    activeLeftFlyout,
    toggleLeftFlyout,
    activeRightPanel,
    toggleRightPanel,
    closeAllPanels,
    setMeasureActive,
    setDrawActive,
    timelinePlaying,
    setTimelinePlaying,
    timelineSpeed,
    setTimelineIndex,
  } = useHimVanStore();

  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [kpis, setKpis] = useState<Record<string, unknown> | null>(null);
  const [loadingAlerts, setLoadingAlerts] = useState(true);
  const [flyTarget, setFlyTarget] = useState<{
    lng: number;
    lat: number;
    zoom?: number;
    pitch?: number;
    bearing?: number;
  } | null>(null);

  const [measureResult, setMeasureResult] = useState<{
    distanceKm: number;
    areaHa: number;
    points: number[][];
  } | null>(null);
  const [drawnFc, setDrawnFc] = useState<GeoJSON.FeatureCollection>({
    type: 'FeatureCollection',
    features: [],
  });

  const [dispatchState, setDispatchState] = useState<{
    open: boolean;
    mode: 'alert' | 'call';
    alert: AlertItem | null;
  }>({ open: false, mode: 'alert', alert: null });

  const [fullInspectorId, setFullInspectorId] = useState<number | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [aRes, kRes] = await Promise.all([api.alerts({}, token), api.kpis()]);
      setAlerts(aRes.items);
      setKpis(kRes);
    } catch {
      // Backend offline fallback handled silently so 3D Uttarakhand base stays live
    } finally {
      setLoadingAlerts(false);
    }
  }, [token]);

  useEffect(() => {
    void loadData();
    const timer = window.setInterval(loadData, 20000);
    return () => window.clearInterval(timer);
  }, [loadData]);

  useEffect(() => {
    const paramId = Number(searchParams.get('alert'));
    if (Number.isFinite(paramId) && paramId > 0) {
      setSelectedAlertId(paramId);
    }
  }, [searchParams, setSelectedAlertId]);

  const selectAlert = useCallback(
    (id: number | null) => {
      if (id !== null) {
        closeAllPanels();
        setSelectedAlertId(id);
        const found = alerts.find((a) => a.id === id);
        const coords = extractCoords(found?.geom);
        if (coords) {
          setFlyTarget({ lng: coords[0], lat: coords[1], zoom: 12.6, pitch: 58 });
        }
        router.replace(`${pathname}?alert=${id}`, { scroll: false });
      } else {
        setSelectedAlertId(null);
        router.replace(pathname, { scroll: false });
      }
    },
    [alerts, closeAllPanels, pathname, router, setSelectedAlertId],
  );

  // Keyboard navigation: `/` (SearchBar), `L` Layers, `A` Alerts, `Esc` Close panels, `Space` Play/Pause
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

      if (e.key === 'Escape') {
        if (fullInspectorId !== null) setFullInspectorId(null);
        else if (dispatchState.open) setDispatchState((s) => ({ ...s, open: false }));
        else if (selectedAlertId !== null) selectAlert(null);
        else closeAllPanels();
      } else if (e.key.toLowerCase() === 'l') {
        e.preventDefault();
        toggleLeftFlyout('layers');
      } else if (e.key.toLowerCase() === 'a') {
        e.preventDefault();
        toggleRightPanel('alerts');
      } else if (e.key === ' ') {
        e.preventDefault();
        setTimelinePlaying(!timelinePlaying);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    closeAllPanels,
    dispatchState.open,
    fullInspectorId,
    selectAlert,
    selectedAlertId,
    setTimelinePlaying,
    timelinePlaying,
    toggleLeftFlyout,
    toggleRightPanel,
  ]);

  // Playback timer
  useEffect(() => {
    if (!timelinePlaying) return;
    const id = window.setInterval(() => {
      const cur = useHimVanStore.getState().timelineIndex;
      setTimelineIndex(cur >= 100 ? 0 : cur + 2);
    }, Math.max(90, 400 / timelineSpeed));
    return () => window.clearInterval(id);
  }, [setTimelineIndex, timelinePlaying, timelineSpeed]);

  // Auto-clear toast
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 4500);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const filteredAlerts = useMemo(
    () =>
      alerts.filter((a) => {
        if (alertTypeFilter !== 'all' && a.type !== alertTypeFilter) return false;
        if (a.priority_score < minScoreFilter) return false;
        return true;
      }),
    [alertTypeFilter, alerts, minScoreFilter],
  );

  const activeFireCount = useMemo(() => {
    const kpiFires = typeof kpis?.active_fires === 'number' ? kpis.active_fires : null;
    if (kpiFires !== null) return kpiFires;
    return alerts.filter((a) => a.type === 'fire').length;
  }, [alerts, kpis]);

  const unverifiedCount = useMemo(
    () => alerts.filter((a) => a.status === 'new' || a.status === 'assigned').length,
    [alerts],
  );

  const handleFlyToRegion = (region: RegionPreset) => {
    setFlyTarget({
      lng: region.lng,
      lat: region.lat,
      zoom: region.zoom,
      pitch: region.pitch,
      bearing: region.bearing,
    });
  };

  const handleExportGeoJson = () => {
    const fc: GeoJSON.FeatureCollection = {
      type: 'FeatureCollection',
      features: filteredAlerts
        .filter((a) => a.geom)
        .map((a) => ({
          type: 'Feature',
          id: a.id,
          geometry: a.geom as GeoJSON.Geometry,
          properties: {
            id: a.id,
            type: a.type,
            status: a.status,
            priority_score: a.priority_score,
            confidence: a.confidence ?? null,
            area_ha: a.area_ha ?? null,
            created_at: a.created_at,
          },
        })),
    };
    downloadTextFile('himvan-uttarakhand-alerts.geojson', 'application/geo+json', JSON.stringify(fc, null, 2));
    setToast('Downloaded himvan-uttarakhand-alerts.geojson');
  };

  const handleExportCsv = () => {
    const header = 'id,type,status,priority_score,confidence,area_ha,lat,lon,created_at';
    const rows = filteredAlerts.map((a) => {
      const c = extractCoords(a.geom);
      return [
        a.id,
        a.type,
        a.status,
        Math.round(a.priority_score),
        a.confidence ?? '',
        a.area_ha ?? '',
        c ? c[1].toFixed(5) : '',
        c ? c[0].toFixed(5) : '',
        a.created_at ?? '',
      ].join(',');
    });
    downloadTextFile('himvan-uttarakhand-alerts.csv', 'text/csv', [header, ...rows].join('\n'));
    setToast('Downloaded himvan-uttarakhand-alerts.csv');
  };

  return (
    <main className="relative h-[100dvh] w-full overflow-hidden bg-[#040d0a] text-emerald-50">
      {/* 1. Full-screen 3D Uttarakhand Map Canvas */}
      <HimVanGlobe
        alerts={filteredAlerts}
        flyTarget={flyTarget}
        onSelectAlert={(id) => selectAlert(id)}
        onMeasureResult={setMeasureResult}
        onDrawGeoJson={setDrawnFc}
      />

      {/* 2. Top-Left minimal logo + single global search bar */}
      <div className="fixed left-3.5 top-3.5 z-30">
        <GlobalSearchBar
          alerts={alerts}
          onFlyTo={(lng, lat, zoom) => setFlyTarget({ lng, lat, zoom: zoom ?? 12.2, pitch: 56 })}
          onSelectAlert={(id) => selectAlert(id)}
        />
      </div>

      {/* 3. Top-Right minimal status chip + profile button */}
      <div className="fixed right-3.5 top-3.5 z-30 flex items-center gap-2">
        <button
          type="button"
          onClick={() => toggleRightPanel('alerts')}
          title="Click to inspect active alerts (A)"
          className="flex items-center gap-2 rounded-full border border-emerald-400/20 bg-[#07130e]/80 px-3 py-1.5 text-xs shadow-[0_8px_28px_rgba(0,0,0,0.45)] backdrop-blur-xl transition hover:border-emerald-400/40"
        >
          <span className="h-2 w-2 rounded-full bg-[#ff5a1f] shadow-[0_0_8px_#ff5a1f]" />
          {loadingAlerts ? (
            <span className="h-3 w-12 animate-pulse rounded bg-emerald-500/20 sm:w-28" />
          ) : (
            <span className="whitespace-nowrap">
              <span className="font-mono font-semibold text-[#ff7b47]">{activeFireCount}</span>{' '}
              <span className="hidden text-emerald-100/80 sm:inline">active fires</span>
              <span className="mx-1.5 text-emerald-400/40">|</span>
              <span className="font-mono font-semibold text-emerald-300">{unverifiedCount}</span>{' '}
              <span className="hidden text-emerald-100/80 sm:inline">new alerts</span>
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={() => toggleRightPanel('profile')}
          aria-label={user ? `Profile (${user.name})` : 'Sign in'}
          title={user ? `${user.name} (${user.role})` : 'Sign in'}
          className={`flex h-9 w-9 items-center justify-center rounded-full border backdrop-blur-xl transition ${
            activeRightPanel === 'profile'
              ? 'border-emerald-400 bg-emerald-400 text-black'
              : 'border-emerald-400/25 bg-[#07130e]/80 text-emerald-200 hover:border-emerald-400/50'
          }`}
        >
          {user ? (
            <span className="font-mono text-xs font-bold">{user.name.slice(0, 2).toUpperCase()}</span>
          ) : (
            <User className="h-4 w-4" />
          )}
        </button>
      </div>

      {/* 4. Left slim icon rail + single flyout */}
      <LeftToolRail
        onFlyToRegion={handleFlyToRegion}
        measureResult={measureResult}
        drawnFeatureCount={drawnFc.features.length}
        onExportDrawn={() => {
          downloadTextFile('himvan-drawn.geojson', 'application/geo+json', JSON.stringify(drawnFc, null, 2));
          setToast('Downloaded custom containment GeoJSON');
        }}
        onClearTools={() => {
          setMeasureActive(false);
          setDrawActive(false);
          setMeasureResult(null);
          setDrawnFc({ type: 'FeatureCollection', features: [] });
        }}
      />

      {/* 5. Right slim icon rail + slide-in Alerts drawer / Settings / Export / Profile */}
      <RightToolRail
        alerts={filteredAlerts}
        unreadCount={unverifiedCount}
        onSelectAlert={(a) => selectAlert(a.id)}
        onExportGeoJson={handleExportGeoJson}
        onExportCsv={handleExportCsv}
      />

      {/* 6. Mobile unified bottom bar (<768px) replacing side rails */}
      <nav
        aria-label="Mobile quick controls"
        className="fixed bottom-2.5 left-3 right-3 z-30 flex items-center justify-around rounded-2xl border border-emerald-400/20 bg-[#07130e]/90 px-2 py-1.5 shadow-2xl backdrop-blur-xl md:hidden"
      >
        <button
          type="button"
          onClick={() => toggleLeftFlyout('layers')}
          className={`flex flex-col items-center gap-0.5 rounded-xl px-2.5 py-1 text-[10px] ${
            activeLeftFlyout === 'layers' ? 'text-emerald-300' : 'text-emerald-100/70'
          }`}
        >
          <Layers className="h-4 w-4" /> Layers
        </button>
        <button
          type="button"
          onClick={() => toggleLeftFlyout('basemap')}
          className={`flex flex-col items-center gap-0.5 rounded-xl px-2.5 py-1 text-[10px] ${
            activeLeftFlyout === 'basemap' ? 'text-emerald-300' : 'text-emerald-100/70'
          }`}
        >
          <MapIcon className="h-4 w-4" /> Map
        </button>
        <button
          type="button"
          onClick={() => toggleLeftFlyout('regions')}
          className={`flex flex-col items-center gap-0.5 rounded-xl px-2.5 py-1 text-[10px] ${
            activeLeftFlyout === 'regions' ? 'text-emerald-300' : 'text-emerald-100/70'
          }`}
        >
          <Compass className="h-4 w-4" /> Regions
        </button>
        <button
          type="button"
          onClick={() => toggleRightPanel('alerts')}
          className={`relative flex flex-col items-center gap-0.5 rounded-xl px-2.5 py-1 text-[10px] ${
            activeRightPanel === 'alerts' ? 'text-emerald-300' : 'text-emerald-100/70'
          }`}
        >
          <BellRing className="h-4 w-4" />
          Alerts
          {unverifiedCount > 0 && (
            <span className="absolute right-1 top-0.5 flex h-3.5 min-w-[14px] items-center justify-center rounded-full bg-[#ff5a1f] px-1 font-mono text-[9px] font-bold text-white">
              {unverifiedCount}
            </span>
          )}
        </button>
        <button
          type="button"
          onClick={() => toggleRightPanel('settings')}
          className={`flex flex-col items-center gap-0.5 rounded-xl px-2.5 py-1 text-[10px] ${
            activeRightPanel === 'settings' ? 'text-emerald-300' : 'text-emerald-100/70'
          }`}
        >
          <Settings className="h-4 w-4" /> Settings
        </button>
      </nav>

      {/* 7. Bottom-center collapsible time scrubber */}
      <TimeScrubber />

      {/* 8. Floating selection card near/for chosen fire or forest alert */}
      <FloatingSelectionCard
        alertId={fullInspectorId === null ? selectedAlertId : null}
        alerts={alerts}
        onClose={() => selectAlert(null)}
        onUpdated={() => void loadData()}
        onFlyTo={(lng, lat, zoom) => setFlyTarget({ lng, lat, zoom: zoom ?? 13.2, pitch: 60 })}
        onOpenDispatch={(mode, alert) => setDispatchState({ open: true, mode, alert })}
        onOpenFullInspector={(id) => setFullInspectorId(id)}
        onRequireAuth={() => {
          toggleRightPanel('profile');
          setToast('Sign in first (officer@demo / demo1234) to verify alerts.');
        }}
      />

      {/* 9. Send Alert / Call Forest Officer Confirmation Modal */}
      <DispatchConfirmModal
        open={dispatchState.open}
        mode={dispatchState.mode}
        alert={dispatchState.alert}
        onClose={() => setDispatchState((s) => ({ ...s, open: false }))}
        onDispatched={(msg) => setToast(msg)}
      />

      {/* 10. Optional Full Before/After Spectral Inspector */}
      {fullInspectorId !== null && (
        <AlertInspector
          alertId={fullInspectorId}
          onClose={() => setFullInspectorId(null)}
          onUpdated={() => void loadData()}
          onFlyTo={(lng, lat) => setFlyTarget({ lng, lat, zoom: 13.2, pitch: 60 })}
        />
      )}

      {/* Dispatch / Action confirmation toast */}
      {toast && (
        <div className="fixed left-1/2 top-16 z-50 flex -translate-x-1/2 items-center gap-2 rounded-full border border-emerald-400/35 bg-[#071610]/95 px-4 py-2 text-xs text-emerald-100 shadow-2xl backdrop-blur-xl">
          <Flame className="h-3.5 w-3.5 text-emerald-300" />
          <span>{toast}</span>
        </div>
      )}
    </main>
  );
}
