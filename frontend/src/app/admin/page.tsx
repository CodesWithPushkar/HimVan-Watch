'use client';

import { useCallback, useEffect, useState } from 'react';
import { Bell, Check, Play, RefreshCw, X } from 'lucide-react';
import TopNav from '@/components/TopNav';
import { api } from '@/lib/api';
import { useHimVanStore } from '@/lib/store';

export default function AdminPage() {
  const { token, user } = useHimVanStore();
  const [deep, setDeep] = useState<Record<string, unknown> | null>(null);
  const [proposals, setProposals] = useState<Array<Record<string, unknown>>>([]);
  const [suppression, setSuppression] = useState<Array<Record<string, unknown>>>([]);
  const [notifications, setNotifications] = useState<Array<Record<string, unknown>>>([]);
  const [yamlConfig, setYamlConfig] = useState<Record<string, unknown> | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [h, sup, notif] = await Promise.all([api.deepHealth(), api.suppressionZones(), api.notifications()]);
      setDeep(h);
      setSuppression(sup.items);
      setNotifications(notif.items);
      if (token && user && ['admin', 'officer'].includes(user.role)) {
        const [prop, cfg] = await Promise.all([api.thresholdProposals(token), api.adminConfig(token)]);
        setProposals(prop.items);
        setYamlConfig(cfg);
      }
    } catch {
      // ignore
    }
  }, [token, user]);

  useEffect(() => {
    void load();
  }, [load]);

  const decide = async (id: number, decision: 'approved' | 'rejected') => {
    if (!token) return;
    await api.decideProposal(id, decision, token);
    setMsg(`Proposal #${id} marked ${decision}`);
    void load();
  };

  const runJob = async (jobName: string) => {
    if (!token) return;
    setMsg(`Running ${jobName}…`);
    await api.triggerJob(jobName, token);
    setMsg(`Job ${jobName} completed`);
    void load();
  };

  const sources = (deep?.sources as Array<Record<string, unknown>> | undefined) ?? [];
  const jobs = (deep?.jobs as Array<Record<string, unknown>> | undefined) ?? [];

  return (
    <main className="min-h-screen bg-[#04060c] px-4 pb-16 pt-24 text-slate-200 sm:px-8">
      <TopNav />
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="glass-panel flex items-center justify-between p-5">
          <div>
            <h1 className="text-xl font-bold text-white">System Status, Automation & Admin Controls</h1>
            <p className="mt-1 text-xs text-slate-400">
              Monitor source health, scheduled autopilot jobs, threshold proposals, suppression zones, and demo notifications.
            </p>
          </div>
          <button type="button" onClick={load} className="flex items-center gap-1.5 rounded-lg border border-white/15 px-3 py-1.5 font-mono text-xs hover:bg-white/10">
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>

        {msg && <div className="rounded-xl border border-emerald-400/30 bg-emerald-500/10 p-3 font-mono text-xs text-emerald-200">{msg}</div>}

        <div className="grid gap-6 lg:grid-cols-2">
          <section className="glass-panel p-5">
            <h2 className="mb-3 font-mono text-xs font-semibold text-emerald-300">DATA SOURCE HEALTH</h2>
            <div className="space-y-2">
              {sources.map((s) => (
                <div key={String(s.source)} className="flex items-center justify-between rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 font-mono text-xs">
                  <span>{String(s.source)}</span>
                  <span className={s.stale ? 'text-amber-300' : 'text-emerald-300'}>
                    {String(s.status).toUpperCase()} {s.age_minutes != null ? `(${s.age_minutes}m)` : ''}
                  </span>
                </div>
              ))}
            </div>
          </section>

          <section className="glass-panel p-5">
            <h2 className="mb-3 font-mono text-xs font-semibold text-cyan-300">AUTOPILOT JOBS</h2>
            <div className="max-h-64 space-y-2 overflow-y-auto pr-1">
              {jobs.map((j) => (
                <div key={String(j.job)} className="flex items-center justify-between rounded-lg border border-white/10 bg-white/[0.02] px-3 py-2 font-mono text-xs">
                  <div>
                    <p className="text-white">{String(j.job)}</p>
                    <p className="text-[10px] text-slate-400">Last: {String(j.last_status)}</p>
                  </div>
                  {token && ['admin', 'officer'].includes(user?.role || '') && (
                    <button
                      type="button"
                      onClick={() => runJob(String(j.job).replace('ingest_firms_and_m1', 'fire_cluster').replace('fire_spread_nowcast', 'fire_spread').replace('satellite_degradation_check', 'degradation_check').replace('fire_risk_inference', 'fire_risk_infer').replace('burn_scar_confirmation', 'burn_scar_confirm').replace('active_learning_selection', 'active_learning').replace('drift_and_thresholds', 'drift_and_thresholds'))}
                      className="flex items-center gap-1 rounded border border-white/15 px-2 py-1 text-[10px] text-cyan-200 hover:bg-white/10"
                    >
                      <Play className="h-3 w-3" /> Run
                    </button>
                  )}
                </div>
              ))}
            </div>
          </section>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <section className="glass-panel p-5">
            <h2 className="mb-3 font-mono text-xs font-semibold text-amber-300">THRESHOLD PROPOSALS (GUARD-RAILED)</h2>
            {proposals.length === 0 ? (
              <p className="text-xs text-slate-400">Sign in as Admin/Officer to review threshold proposals.</p>
            ) : (
              <div className="space-y-2">
                {proposals.map((p) => (
                  <div key={String(p.id)} className="rounded-lg border border-white/10 bg-white/[0.02] p-3 text-xs space-y-2">
                    <div className="flex items-center justify-between font-mono text-[10px]">
                      <span className="text-amber-300">Proposal #{String(p.id)}</span>
                      <span>{String(p.status)}</span>
                    </div>
                    <p className="text-slate-300">{String(p.rationale)}</p>
                    <pre className="overflow-x-auto rounded bg-black/40 p-2 font-mono text-[10px] text-cyan-200">
                      {JSON.stringify(p.params)}
                    </pre>
                    {p.status === 'pending' && user?.role === 'admin' && (
                      <div className="flex gap-2">
                        <button type="button" onClick={() => decide(Number(p.id), 'approved')} className="flex items-center gap-1 rounded bg-emerald-500/20 px-2.5 py-1 font-mono text-[10px] text-emerald-200">
                          <Check className="h-3 w-3" /> Approve
                        </button>
                        <button type="button" onClick={() => decide(Number(p.id), 'rejected')} className="flex items-center gap-1 rounded bg-red-500/20 px-2.5 py-1 font-mono text-[10px] text-red-200">
                          <X className="h-3 w-3" /> Reject
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="glass-panel p-5">
            <h2 className="mb-3 flex items-center gap-2 font-mono text-xs font-semibold text-emerald-300">
              <Bell className="h-4 w-4" /> DEMO TELEGRAM / BRIEF NOTIFICATIONS
            </h2>
            <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
              {notifications.length === 0 ? (
                <p className="text-xs text-slate-400">No notifications dispatched yet.</p>
              ) : (
                notifications.map((n) => (
                  <div key={String(n.id)} className="rounded-lg border border-white/10 bg-white/[0.02] p-2.5 text-xs">
                    <div className="flex justify-between font-mono text-[10px] text-cyan-300">
                      <span>{String(n.channel)} · {String(n.language).toUpperCase()}</span>
                      <span className="text-slate-500">{new Date(String(n.created_at)).toLocaleString()}</span>
                    </div>
                    <p className="mt-1 whitespace-pre-line text-slate-200">{String(n.message)}</p>
                  </div>
                ))
              )}
            </div>
          </section>
        </div>

        <section className="glass-panel p-5">
          <h2 className="mb-3 font-mono text-xs font-semibold text-slate-300">SUPPRESSION ZONES ({suppression.length}) & CONFIG SNAPSHOT</h2>
          {yamlConfig && (
            <pre className="max-h-64 overflow-auto rounded-lg bg-black/50 p-3 font-mono text-[10px] text-slate-300">
              {JSON.stringify(yamlConfig, null, 2)}
            </pre>
          )}
        </section>
      </div>
    </main>
  );
}
