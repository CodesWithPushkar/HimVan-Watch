'use client';

import { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import TopNav from '@/components/TopNav';
import { api } from '@/lib/api';

export default function AnalyticsPage() {
  const [kpis, setKpis] = useState<Record<string, unknown> | null>(null);
  const [trends, setTrends] = useState<{ daily_alerts: Array<Record<string, unknown>>; by_division: Array<Record<string, unknown>> }>({
    daily_alerts: [],
    by_division: [],
  });
  const [models, setModels] = useState<Array<Record<string, unknown>>>([]);

  useEffect(() => {
    void (async () => {
      try {
        const [k, tr, m] = await Promise.all([api.kpis(), api.trends(), api.models()]);
        setKpis(k);
        setTrends(tr);
        setModels(m.models);
      } catch {
        // offline fallback
      }
    })();
  }, []);

  return (
    <main className="min-h-screen bg-[#04060c] px-4 pb-16 pt-24 text-slate-200 sm:px-8">
      <TopNav kpis={kpis} />
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="glass-panel p-5">
          <h1 className="text-xl font-bold text-white">Analytics, Evaluation & Model Governance</h1>
          <p className="mt-1 text-xs text-slate-400">
            All metrics below are computed strictly from recorded database alerts, human field verdicts, and spatial-block/forward-time evaluation scripts.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-4">
          {[
            ['Active Fires', String(kpis?.active_fires ?? '—'), 'text-[#ff6b2c]'],
            ['Verified-True Rate', kpis?.verified_true_rate != null ? `${Math.round(Number(kpis.verified_true_rate) * 100)}%` : '—', 'text-emerald-300'],
            ['Median Ack Time', kpis?.median_verification_hours != null ? `${String(kpis.median_verification_hours)} h` : '—', 'text-cyan-300'],
            ['Suspected Loss (30d)', `${String(kpis?.suspected_loss_ha_30d ?? 0)} ha`, 'text-amber-300'],
          ].map(([label, val, cls]) => (
            <div key={label} className="glass-panel p-4">
              <p className="font-mono text-[10px] uppercase text-slate-400">{label}</p>
              <p className={`mt-2 text-2xl font-bold ${cls}`}>{val}</p>
            </div>
          ))}
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="glass-panel p-4">
            <h2 className="mb-3 font-mono text-xs font-semibold text-emerald-300">DAILY ALERT VOLUME</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trends.daily_alerts}>
                  <CartesianGrid stroke="rgba(255,255,255,0.08)" strokeDasharray="3 3" />
                  <XAxis dataKey="date" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#070b14', border: '1px solid rgba(255,255,255,0.15)', fontSize: 11 }} />
                  <Legend />
                  <Line type="monotone" dataKey="fire" stroke="#ff6b2c" strokeWidth={2} />
                  <Line type="monotone" dataKey="felling" stroke="#f59e0b" strokeWidth={2} />
                  <Line type="monotone" dataKey="regen" stroke="#34d399" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="glass-panel p-4">
            <h2 className="mb-3 font-mono text-xs font-semibold text-cyan-300">VERIFICATION OUTCOMES BY DIVISION</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trends.by_division}>
                  <CartesianGrid stroke="rgba(255,255,255,0.08)" strokeDasharray="3 3" />
                  <XAxis dataKey="division" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#070b14', border: '1px solid rgba(255,255,255,0.15)', fontSize: 11 }} />
                  <Legend />
                  <Bar dataKey="verified_true" stackId="a" fill="#34d399" />
                  <Bar dataKey="verified_false" stackId="a" fill="#ef4444" />
                  <Bar dataKey="pending" stackId="a" fill="#f59e0b" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <div className="glass-panel p-5">
          <h2 className="mb-3 font-mono text-xs font-semibold text-amber-300">MODEL REGISTRY (CHAMPION / CHALLENGER)</h2>
          {models.length === 0 ? (
            <p className="text-xs text-slate-400">No models registered yet. Run Phase 3/4/5 training pipelines.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left font-mono text-xs">
                <thead>
                  <tr className="border-b border-white/10 text-slate-400">
                    <th className="py-2">Model</th>
                    <th className="py-2">Version</th>
                    <th className="py-2">Status</th>
                    <th className="py-2">Metrics</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map((m) => (
                    <tr key={String(m.id)} className="border-b border-white/5">
                      <td className="py-2 text-white">{String(m.name)}</td>
                      <td className="py-2 text-cyan-300">{String(m.version)}</td>
                      <td className="py-2">
                        <span className={`rounded px-2 py-0.5 text-[10px] ${m.status === 'champion' ? 'bg-emerald-500/20 text-emerald-300' : 'bg-white/10 text-slate-300'}`}>
                          {String(m.status)}
                        </span>
                      </td>
                      <td className="py-2 text-slate-300">{JSON.stringify(m.metrics)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
