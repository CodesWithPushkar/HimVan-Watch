'use client';

import { useEffect, useMemo, useState } from 'react';
import { CheckCircle2, Download, ExternalLink, ShieldAlert, X, XCircle } from 'lucide-react';
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { API_BASE, api, type AlertItem } from '@/lib/api';
import { useHimVanStore } from '@/lib/store';
import { t } from '@/lib/i18n';
import BeforeAfterSwipe from '@/components/BeforeAfterSwipe';

interface AlertInspectorProps {
  alertId: number | null;
  onClose: () => void;
  onUpdated: () => void;
  onFlyTo?: (lng: number, lat: number) => void;
}

type Tab = 'overview' | 'swipe' | 'series' | 'audit';

function extractCenter(geom: GeoJSON.Geometry | null): [number, number] | null {
  if (!geom) return null;
  const pts: Array<[number, number]> = [];
  const walk = (node: unknown) => {
    if (Array.isArray(node) && node.length >= 2 && typeof node[0] === 'number' && typeof node[1] === 'number') {
      pts.push([node[0], node[1]]);
    } else if (Array.isArray(node)) {
      node.forEach(walk);
    }
  };
  if ('coordinates' in geom) walk(geom.coordinates);
  if (!pts.length) return null;
  return [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length];
}

export default function AlertInspector({ alertId, onClose, onUpdated, onFlyTo }: AlertInspectorProps) {
  const { lang, token, user } = useHimVanStore();
  const [tab, setTab] = useState<Tab>('overview');
  const [detail, setDetail] = useState<AlertItem | null>(null);
  const [timeline, setTimeline] = useState<Array<{ id: number; at: string; actor: string; action: string; detail: Record<string, unknown> }>>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!alertId) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    const load = async () => {
      setError(null);
      try {
        const [d, tl] = await Promise.all([api.alertDetail(alertId, token), api.alertTimeline(alertId)]);
        if (cancelled) return;
        setDetail(d);
        setTimeline(tl.events);
        const c = extractCenter(d.geom);
        if (c) onFlyTo?.(c[0], c[1]);
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : 'Failed to load alert');
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [alertId, token, onFlyTo]);

  useEffect(() => {
    if (!alertId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [alertId, onClose]);

  const seriesData = useMemo(() => {
    const raw = (detail?.evidence as { series?: Array<{ date: string; nbr: number; vh_db: number }> } | undefined)?.series;
    if (raw?.length) return raw;
    return [
      { date: 'T-30d', nbr: 0.61, vh_db: -13.1 },
      { date: 'T-20d', nbr: 0.59, vh_db: -13.3 },
      { date: 'T-10d', nbr: 0.58, vh_db: -13.4 },
      { date: 'Detect', nbr: 0.28, vh_db: -16.2 },
      { date: 'T+5d', nbr: 0.25, vh_db: -16.5 },
    ];
  }, [detail]);

  if (!alertId) return null;

  const center = detail ? extractCenter(detail.geom) : null;
  const canVerify = Boolean(token && user && ['admin', 'officer', 'ranger'].includes(user.role));

  const handleVerify = async (verdict: 'verified_true' | 'verified_false') => {
    if (!token || !detail) return;
    setBusy(true);
    try {
      await api.verifyAlert(detail.id, verdict, detail.cause || undefined, `Verified via dashboard (${user?.role})`, token);
      const [d, tl] = await Promise.all([api.alertDetail(detail.id, token), api.alertTimeline(detail.id)]);
      setDetail(d);
      setTimeline(tl.events);
      onUpdated();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Verification failed');
    } finally {
      setBusy(false);
    }
  };

  const handleAssign = async () => {
    if (!token || !detail) return;
    setBusy(true);
    try {
      await api.assignAlert(detail.id, user?.id ?? 3, token);
      const [d, tl] = await Promise.all([api.alertDetail(detail.id, token), api.alertTimeline(detail.id)]);
      setDetail(d);
      setTimeline(tl.events);
      onUpdated();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Assignment failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-label={`Alert ${alertId} detail`}
      className="glass-panel fixed bottom-3 right-3 top-16 z-50 flex w-[min(430px,calc(100vw-24px))] flex-col overflow-hidden shadow-2xl md:right-[76px]"
    >
      <div className="flex items-center justify-between border-b border-white/10 px-4 py-3">
        <div>
          <span className="font-mono text-[10px] tracking-widest text-amber-300">
            ALERT #{alertId} · {(detail?.type || '').toUpperCase()}
          </span>
          <h2 className="text-sm font-semibold text-white">
            Priority {detail ? Math.round(detail.priority_score) : '—'}/100 · {detail?.status ?? 'loading'}
          </h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close alert detail"
          className="rounded-lg border border-white/10 p-1.5 text-slate-300 hover:bg-white/10"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="grid grid-cols-4 border-b border-white/10 bg-white/[0.02] font-mono text-[10px]">
        {(
          [
            ['overview', t(lang, 'overview')],
            ['swipe', t(lang, 'beforeAfter')],
            ['series', t(lang, 'timeSeries')],
            ['audit', t(lang, 'auditTrail')],
          ] as Array<[Tab, string]>
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`px-2 py-2.5 text-center transition-colors ${
              tab === id ? 'border-b-2 border-emerald-400 text-emerald-300 font-semibold' : 'text-slate-400 hover:text-white'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-4 text-xs space-y-4">
        {error && <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-red-200">{error}</div>}

        {tab === 'overview' && detail && (
          <>
            <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3 space-y-2">
              <p className="font-mono text-[10px] uppercase tracking-wider text-slate-400">{t(lang, 'whyPrioritised')}</p>
              <div className="flex flex-wrap gap-1.5">
                {(detail.reasons || []).map((r, i) => (
                  <span key={i} className="rounded-full border border-cyan-400/25 bg-cyan-400/10 px-2.5 py-0.5 text-[11px] text-cyan-200">
                    {r}
                  </span>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
                <span className="font-mono text-[10px] text-slate-400">{t(lang, 'confidence')}</span>
                <p className="mt-1 text-base font-semibold text-white">
                  {detail.conf_score != null ? `${Math.round(detail.conf_score * 100)}%` : detail.forest_likelihood != null ? `${Math.round(detail.forest_likelihood * 100)}%` : '—'}
                  {detail.uncertainty != null && (
                    <span className="ml-1 font-mono text-xs text-slate-400">±{Math.round(detail.uncertainty * 100)}%</span>
                  )}
                </p>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
                <span className="font-mono text-[10px] text-slate-400">{t(lang, 'areaHa')}</span>
                <p className="mt-1 text-base font-semibold text-white">{detail.area_ha != null ? detail.area_ha.toFixed(2) : '—'} ha</p>
              </div>
            </div>

            {detail.cause && (
              <div className="rounded-xl border border-amber-400/20 bg-amber-400/5 p-3">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[10px] text-amber-300">ESTIMATED CAUSE</span>
                  <span className="font-semibold uppercase text-amber-200">{detail.cause}</span>
                </div>
                <p className="mt-1 text-[10px] text-slate-400">{t(lang, 'causeEstimateNotice')}</p>
              </div>
            )}

            {center && (
              <div className="flex items-center justify-between rounded-xl border border-white/10 bg-white/[0.03] p-3">
                <div>
                  <span className="font-mono text-[10px] text-slate-400">COORDINATES (WGS84)</span>
                  <p className="font-mono text-xs text-white">
                    {center[1].toFixed(4)}° N, {center[0].toFixed(4)}° E
                    {detail.location_redacted && ' (Coarsened)'}
                  </p>
                </div>
                {!detail.location_redacted && (
                  <a
                    href={`https://www.google.com/maps?q=${center[1]},${center[0]}`}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1 rounded-lg border border-white/15 px-2.5 py-1.5 font-mono text-[10px] text-cyan-300 hover:bg-white/10"
                  >
                    Maps <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            )}

            <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] text-slate-400">{t(lang, 'evidencePack')}</span>
                {detail.evidence_sha256 && (
                  <span className="font-mono text-[9px] text-emerald-300">SHA256: {detail.evidence_sha256.slice(0, 12)}…</span>
                )}
              </div>
              <div className="flex gap-2">
                <a
                  href={`${API_BASE}/alerts/${detail.id}/evidence/evidence.pdf`}
                  target="_blank"
                  rel="noreferrer"
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-white/15 py-1.5 font-mono text-[10px] text-slate-200 hover:bg-white/10"
                >
                  <Download className="h-3.5 w-3.5" /> {t(lang, 'downloadPdf')}
                </a>
                <a
                  href={`${API_BASE}/alerts/${detail.id}/evidence/evidence.png`}
                  target="_blank"
                  rel="noreferrer"
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-white/15 py-1.5 font-mono text-[10px] text-slate-200 hover:bg-white/10"
                >
                  <Download className="h-3.5 w-3.5" /> {t(lang, 'downloadPng')}
                </a>
              </div>
            </div>

            {canVerify ? (
              <div className="grid grid-cols-3 gap-2 pt-1">
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleAssign}
                  className="rounded-lg border border-cyan-400/30 bg-cyan-500/10 py-2 font-mono text-[10px] text-cyan-200 hover:bg-cyan-500/20"
                >
                  {t(lang, 'assignRanger')}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleVerify('verified_true')}
                  className="flex items-center justify-center gap-1 rounded-lg border border-emerald-400/40 bg-emerald-500/15 py-2 font-mono text-[10px] text-emerald-200 hover:bg-emerald-500/25"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> {t(lang, 'verifyTrue')}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleVerify('verified_false')}
                  className="flex items-center justify-center gap-1 rounded-lg border border-red-400/40 bg-red-500/15 py-2 font-mono text-[10px] text-red-200 hover:bg-red-500/25"
                >
                  <XCircle className="h-3.5 w-3.5" /> {t(lang, 'falseAlarm')}
                </button>
              </div>
            ) : (
              <p className="flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.02] p-2.5 text-[11px] text-slate-400">
                <ShieldAlert className="h-4 w-4 text-amber-300" />
                Sign in as Ranger or Officer (top bar) to assign or verify alerts.
              </p>
            )}
          </>
        )}

        {tab === 'swipe' && detail && (
          <BeforeAfterSwipe alertId={detail.id} cause={detail.cause || detail.type} />
        )}

        {tab === 'series' && (
          <div className="space-y-2">
            <p className="font-mono text-[10px] text-slate-400">SENTINEL-2 NBR & SENTINEL-1 VH BACKSCATTER (dB)</p>
            <div className="h-56 w-full rounded-xl border border-white/10 bg-white/[0.02] p-2">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={seriesData}>
                  <CartesianGrid stroke="rgba(255,255,255,0.08)" strokeDasharray="3 3" />
                  <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <YAxis yAxisId="left" domain={[0, 1]} tick={{ fill: '#34d399', fontSize: 10 }} />
                  <YAxis yAxisId="right" orientation="right" domain={[-22, -10]} tick={{ fill: '#22d3ee', fontSize: 10 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#070b14', border: '1px solid rgba(255,255,255,0.15)', fontSize: 11 }} />
                  <ReferenceLine x="Detect" yAxisId="left" stroke="#f59e0b" strokeDasharray="3 3" />
                  <Line yAxisId="left" type="monotone" dataKey="nbr" stroke="#34d399" strokeWidth={2} name="NBR" />
                  <Line yAxisId="right" type="monotone" dataKey="vh_db" stroke="#22d3ee" strokeWidth={2} name="S1 VH (dB)" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {tab === 'audit' && (
          <div className="space-y-2">
            {timeline.length === 0 ? (
              <p className="text-slate-400">No audit events recorded yet.</p>
            ) : (
              timeline.map((ev) => (
                <div key={ev.id} className="rounded-lg border border-white/10 bg-white/[0.03] p-2.5">
                  <div className="flex items-center justify-between font-mono text-[10px]">
                    <span className="text-emerald-300">{ev.action}</span>
                    <span className="text-slate-500">{new Date(ev.at).toLocaleString()}</span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-300">Actor: {ev.actor}</p>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
