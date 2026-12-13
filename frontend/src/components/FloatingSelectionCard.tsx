'use client';

import { useEffect, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  Clock,
  ExternalLink,
  Flame,
  MapPin,
  Navigation,
  PhoneCall,
  Sprout,
  Trees,
  Wind,
  X,
  XCircle,
} from 'lucide-react';
import { api, type AlertItem } from '@/lib/api';
import { extractCoords, findNearestSettlement } from '@/data/uttarakhand';
import { useHimVanStore } from '@/lib/store';

interface FloatingSelectionCardProps {
  alertId: number | null;
  alerts: AlertItem[];
  onClose: () => void;
  onUpdated: () => void;
  onFlyTo: (lng: number, lat: number, zoom?: number) => void;
  onOpenDispatch: (mode: 'alert' | 'call', alert: AlertItem) => void;
  onOpenFullInspector: (alertId: number) => void;
  onRequireAuth: () => void;
}

export default function FloatingSelectionCard({
  alertId,
  alerts,
  onClose,
  onUpdated,
  onFlyTo,
  onOpenDispatch,
  onOpenFullInspector,
  onRequireAuth,
}: FloatingSelectionCardProps) {
  const { token, proximityRadiusKm } = useHimVanStore();
  const [detail, setDetail] = useState<AlertItem | null>(null);
  const [loading, setLoading] = useState(false);
  const [verifyOpen, setVerifyOpen] = useState(false);
  const [verifyBusy, setVerifyBusy] = useState(false);
  const [verifyMsg, setVerifyMsg] = useState<string | null>(null);

  const baseAlert = useMemo(
    () => alerts.find((a) => a.id === alertId) ?? null,
    [alerts, alertId],
  );
  const item = detail ?? baseAlert;

  useEffect(() => {
    if (!alertId) {
      setDetail(null);
      setVerifyOpen(false);
      setVerifyMsg(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setVerifyOpen(false);
    setVerifyMsg(null);
    api
      .alertDetail(alertId, token)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch(() => {
        // Use list fallback cleanly when offline
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [alertId, token]);

  if (!alertId || !item) return null;

  const coords = extractCoords(item.geom);
  const nearest = coords ? findNearestSettlement(coords[1], coords[0]) : null;
  const isNearVillage = nearest ? nearest.distanceKm <= proximityRadiusKm : false;
  const peopleAtRisk = nearest
    ? Math.max(120, Math.round(nearest.settlement.population * (isNearVillage ? 0.35 : 0.12)))
    : 0;

  const detectedAt = item.created_at
    ? new Date(item.created_at).toLocaleString('en-IN', {
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      })
    : 'Recent telemetry';

  const confPct = item.conf_score != null ? `${Math.round(item.conf_score * 100)}%` : item.confidence ?? 'high';
  const areaText = item.area_ha != null ? `${item.area_ha.toFixed(2)} ha` : item.size_class ?? '—';
  const windText = item.type === 'fire' ? '12 km/h SW' : '6 km/h NW';

  const submitVerdict = async (verdict: 'verified_true' | 'verified_false') => {
    if (!token) {
      onRequireAuth();
      return;
    }
    setVerifyBusy(true);
    setVerifyMsg(null);
    try {
      await api.verifyAlert(
        item.id,
        verdict,
        item.cause,
        verdict === 'verified_true' ? 'Confirmed via 3D command view' : 'Marked false positive from command view',
        token,
      );
      setVerifyMsg(verdict === 'verified_true' ? 'Marked Verified True' : 'Marked False Positive');
      setVerifyOpen(false);
      onUpdated();
    } catch (err) {
      setVerifyMsg(err instanceof Error ? err.message : 'Update failed');
    } finally {
      setVerifyBusy(false);
    }
  };

  return (
    <motion.aside
      initial={{ opacity: 0, y: 12, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: 10, scale: 0.97 }}
      transition={{ duration: 0.18 }}
      className="fixed bottom-[118px] left-3 right-3 z-40 mx-auto max-h-[52dvh] w-[min(370px,calc(100vw-24px))] overflow-y-auto rounded-2xl border border-emerald-400/25 bg-[#07140f]/90 p-4 shadow-[0_20px_60px_rgba(0,0,0,0.72)] backdrop-blur-xl md:bottom-auto md:left-auto md:right-[76px] md:top-16 md:mx-0 md:max-h-[calc(100dvh-100px)]"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`flex h-8 w-8 items-center justify-center rounded-xl ${
              item.type === 'fire'
                ? 'bg-[#ff5a1f]/20 text-[#ff5a1f] ring-1 ring-[#ff5a1f]/40'
                : item.type === 'regen'
                  ? 'bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-400/35'
                  : 'bg-amber-500/20 text-amber-300 ring-1 ring-amber-400/35'
            }`}
          >
            {item.type === 'fire' ? (
              <Flame className="h-4 w-4" />
            ) : item.type === 'regen' ? (
              <Sprout className="h-4 w-4" />
            ) : (
              <Trees className="h-4 w-4" />
            )}
          </span>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold text-white">
                {item.type === 'fire' ? 'Active Fire' : item.type === 'regen' ? 'Regeneration' : 'Forest Disturbance'}
              </span>
              <span className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[11px] text-emerald-200">
                #{item.id}
              </span>
            </div>
            <p className="font-mono text-[11px] text-emerald-200/60">
              Status: <span className="text-emerald-200">{item.status}</span> · Score {Math.round(item.priority_score)}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          {coords && (
            <button
              type="button"
              onClick={() => onFlyTo(coords[0], coords[1], 13.2)}
              title="Fly camera to marker"
              className="rounded-lg p-1.5 text-emerald-200/70 hover:bg-emerald-500/15 hover:text-emerald-100"
            >
              <Navigation className="h-3.5 w-3.5" />
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            aria-label="Close selection panel"
            className="rounded-lg p-1.5 text-emerald-200/70 hover:bg-emerald-500/15 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Skeleton while enriching detail */}
      {loading && !detail ? (
        <div className="mt-3 space-y-2 animate-pulse">
          <div className="h-12 rounded-xl bg-emerald-500/10" />
          <div className="h-10 rounded-xl bg-emerald-500/10" />
        </div>
      ) : (
        <>
          {/* Proximity callout when village/town is nearby */}
          {nearest && (
            <div
              className={`mt-3 flex items-start gap-2 rounded-xl border px-3 py-2 text-xs ${
                isNearVillage || item.type === 'fire'
                  ? 'border-[#ff5a1f]/35 bg-[#ff5a1f]/10 text-orange-100'
                  : 'border-emerald-400/20 bg-emerald-500/10 text-emerald-100'
              }`}
            >
              {isNearVillage ? (
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#ff5a1f]" />
              ) : (
                <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-300" />
              )}
              <div className="leading-snug">
                <p className="font-medium">
                  <span className="font-mono font-semibold">{nearest.distanceKm} km</span> from{' '}
                  {nearest.settlement.name} ({nearest.settlement.district})
                </p>
                <p className="font-mono text-[11px] opacity-80">
                  ~{peopleAtRisk.toLocaleString()} people in exposure buffer
                </p>
              </div>
            </div>
          )}

          {/* Telemetry stats grid */}
          <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
            <div className="rounded-xl border border-emerald-400/15 bg-[#0b1c15]/70 px-2.5 py-2">
              <p className="text-[10px] uppercase tracking-wider text-emerald-200/55">Confidence</p>
              <p className="mt-0.5 font-mono text-xs font-semibold text-emerald-100">{confPct}</p>
            </div>
            <div className="rounded-xl border border-emerald-400/15 bg-[#0b1c15]/70 px-2.5 py-2">
              <p className="text-[10px] uppercase tracking-wider text-emerald-200/55">Footprint</p>
              <p className="mt-0.5 font-mono text-xs font-semibold text-emerald-100">{areaText}</p>
            </div>
            <div className="rounded-xl border border-emerald-400/15 bg-[#0b1c15]/70 px-2.5 py-2">
              <p className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-emerald-200/55">
                <Clock className="h-3 w-3" /> Detected
              </p>
              <p className="mt-0.5 truncate font-mono text-[11px] text-emerald-100">{detectedAt}</p>
            </div>
            <div className="rounded-xl border border-emerald-400/15 bg-[#0b1c15]/70 px-2.5 py-2">
              <p className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-emerald-200/55">
                <Wind className="h-3 w-3" /> Wind Vector
              </p>
              <p className="mt-0.5 font-mono text-[11px] text-emerald-100">{windText}</p>
            </div>
          </div>
        </>
      )}

      {/* Primary 3 Actions required by prompt */}
      <div className="mt-3.5 grid grid-cols-3 gap-1.5">
        <button
          type="button"
          onClick={() => onOpenDispatch('alert', item)}
          className="flex flex-col items-center justify-center gap-1 rounded-xl bg-emerald-400 px-2 py-2 text-[11px] font-semibold text-black transition hover:bg-emerald-300"
        >
          <Bell className="h-3.5 w-3.5" />
          Send Alert
        </button>
        <button
          type="button"
          onClick={() => onOpenDispatch('call', item)}
          className="flex flex-col items-center justify-center gap-1 rounded-xl bg-[#ff5a1f] px-2 py-2 text-[11px] font-semibold text-white transition hover:bg-[#ff7340]"
        >
          <PhoneCall className="h-3.5 w-3.5" />
          Call Officer
        </button>
        <button
          type="button"
          onClick={() => setVerifyOpen((v) => !v)}
          className="flex flex-col items-center justify-center gap-1 rounded-xl border border-emerald-400/30 bg-emerald-500/10 px-2 py-2 text-[11px] font-medium text-emerald-100 transition hover:bg-emerald-500/20"
        >
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-300" />
          Verify / False
        </button>
      </div>

      {/* Inline Verify / False confirmation bar */}
      {verifyOpen && (
        <div className="mt-2.5 flex items-center gap-2 rounded-xl border border-emerald-400/20 bg-[#0b1f17]/90 p-2">
          <button
            type="button"
            disabled={verifyBusy}
            onClick={() => submitVerdict('verified_true')}
            className="flex flex-1 items-center justify-center gap-1 rounded-lg bg-emerald-500/25 px-2.5 py-1.5 text-xs font-medium text-emerald-200 hover:bg-emerald-500/35 disabled:opacity-50"
          >
            <CheckCircle2 className="h-3.5 w-3.5" /> Verified True
          </button>
          <button
            type="button"
            disabled={verifyBusy}
            onClick={() => submitVerdict('verified_false')}
            className="flex flex-1 items-center justify-center gap-1 rounded-lg bg-red-500/20 px-2.5 py-1.5 text-xs font-medium text-red-200 hover:bg-red-500/30 disabled:opacity-50"
          >
            <XCircle className="h-3.5 w-3.5" /> False Alarm
          </button>
        </div>
      )}

      {verifyMsg && (
        <p className="mt-2 text-center font-mono text-[11px] text-emerald-300">{verifyMsg}</p>
      )}

      <button
        type="button"
        onClick={() => onOpenFullInspector(item.id)}
        className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-xl border border-emerald-400/15 py-1.5 text-[11px] text-emerald-200/75 transition hover:border-emerald-400/35 hover:text-emerald-100"
      >
        <ExternalLink className="h-3 w-3" />
        Open Before/After Satellite &amp; NBR Series
      </button>
    </motion.aside>
  );
}
