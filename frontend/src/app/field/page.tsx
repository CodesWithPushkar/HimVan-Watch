'use client';

import { useEffect, useState } from 'react';
import { Camera, CheckCircle2, MapPin, Navigation, RefreshCw, WifiOff, XCircle } from 'lucide-react';
import TopNav from '@/components/TopNav';
import { api, type AlertItem } from '@/lib/api';
import { useHimVanStore } from '@/lib/store';
import { t } from '@/lib/i18n';

interface QueuedReport {
  id: string;
  alertId: number;
  verdict: 'verified_true' | 'verified_false';
  cause: string;
  notes: string;
  lat: number | null;
  lon: number | null;
  createdAt: string;
}

const QUEUE_KEY = 'himvan.field.offlineQueue';

export default function FieldPwaPage() {
  const { lang, setLang, token, setAuth } = useHimVanStore();
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [queue, setQueue] = useState<QueuedReport[]>([]);
  const [online, setOnline] = useState(true);
  const [gps, setGps] = useState<{ lat: number; lon: number } | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [cause, setCause] = useState('felling');
  const [notes, setNotes] = useState('');
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    setLang('hi'); // Hindi-first option on Field PWA per spec §16.2
    if (typeof window !== 'undefined') {
      setOnline(navigator.onLine);
      const saved = localStorage.getItem(QUEUE_KEY);
      if (saved) {
        try { setQueue(JSON.parse(saved)); } catch { /* ignore */ }
      }
      if ('serviceWorker' in navigator) {
        navigator.serviceWorker.register('/sw.js').catch(() => {});
      }
      navigator.geolocation?.getCurrentPosition(
        (pos) => setGps({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
        () => {},
      );
      const onOnline = () => setOnline(true);
      const onOffline = () => setOnline(false);
      window.addEventListener('online', onOnline);
      window.addEventListener('offline', onOffline);
      return () => {
        window.removeEventListener('online', onOnline);
        window.removeEventListener('offline', onOffline);
      };
    }
  }, [setLang]);

  useEffect(() => {
    void (async () => {
      try {
        const res = await api.alerts({}, token);
        setAlerts(res.items);
        if (res.items.length && selectedId == null) setSelectedId(res.items[0].id);
      } catch {
        // use cached alerts if offline
      }
    })();
  }, [token, selectedId]);

  const saveQueue = (next: QueuedReport[]) => {
    setQueue(next);
    if (typeof window !== 'undefined') localStorage.setItem(QUEUE_KEY, JSON.stringify(next));
  };

  const quickRangerLogin = async () => {
    const res = await api.login('ranger@demo', 'demo1234');
    setAuth(res.access_token, res.user);
    setStatusMsg('Logged in as Ranger Bisht (ranger@demo)');
  };

  const submitVerdict = async (verdict: 'verified_true' | 'verified_false') => {
    if (!selectedId) return;
    if (!online || !token) {
      const entry: QueuedReport = {
        id: `${Date.now()}`,
        alertId: selectedId,
        verdict,
        cause,
        notes,
        lat: gps?.lat ?? 30.08,
        lon: gps?.lon ?? 78.72,
        createdAt: new Date().toISOString(),
      };
      saveQueue([...queue, entry]);
      setStatusMsg('Saved to offline queue (sync when online & signed in).');
      setNotes('');
      return;
    }

    const fd = new FormData();
    fd.append('alert_id', String(selectedId));
    fd.append('verdict', verdict);
    fd.append('cause', cause);
    fd.append('notes', notes || 'Field check completed');
    if (gps) {
      fd.append('lat', String(gps.lat));
      fd.append('lon', String(gps.lon));
    }
    if (photoFile) fd.append('photo', photoFile);
    await api.submitFieldReport(fd, token);
    setStatusMsg(`Field report synced for Alert #${selectedId} (${verdict}).`);
    setNotes('');
    setPhotoFile(null);
  };

  const syncOfflineQueue = async () => {
    if (!token || !queue.length) return;
    const remaining: QueuedReport[] = [];
    for (const item of queue) {
      try {
        const fd = new FormData();
        fd.append('alert_id', String(item.alertId));
        fd.append('verdict', item.verdict);
        fd.append('cause', item.cause);
        fd.append('notes', item.notes);
        if (item.lat != null) fd.append('lat', String(item.lat));
        if (item.lon != null) fd.append('lon', String(item.lon));
        await api.submitFieldReport(fd, token);
      } catch {
        remaining.push(item);
      }
    }
    saveQueue(remaining);
    setStatusMsg(`Synced ${queue.length - remaining.length} queued report(s).`);
  };

  const selected = alerts.find((a) => a.id === selectedId) || null;
  const coords = (() => {
    const g = selected?.geom;
    if (!g || !('coordinates' in g)) return null;
    let c: unknown = g.coordinates;
    while (Array.isArray(c) && Array.isArray(c[0])) c = c[0];
    if (Array.isArray(c) && typeof c[0] === 'number' && typeof c[1] === 'number') return [c[0], c[1]];
    return null;
  })();

  return (
    <main className="min-h-screen bg-[#04060c] px-4 pb-20 pt-24 text-slate-100">
      <TopNav />
      <div className="mx-auto max-w-md space-y-4">
        <div className="glass-panel flex items-center justify-between p-4">
          <div>
            <h1 className="text-base font-bold text-white">{t(lang, 'fieldApp')} · रेंजर फील्ड ऐप</h1>
            <p className="font-mono text-[10px] text-slate-400">
              {online ? 'ONLINE' : 'OFFLINE'} · GPS: {gps ? `${gps.lat.toFixed(4)}, ${gps.lon.toFixed(4)}` : 'Demo (Pauri)'}
            </p>
          </div>
          {!online && <WifiOff className="h-5 w-5 text-amber-300" />}
        </div>

        {!token && (
          <button
            type="button"
            onClick={quickRangerLogin}
            className="w-full rounded-xl bg-amber-400/90 py-2.5 font-mono text-xs font-bold text-black"
          >
            1-Tap Demo Ranger Login (ranger@demo)
          </button>
        )}

        {queue.length > 0 && (
          <div className="glass-panel flex items-center justify-between p-3 text-xs">
            <span className="font-mono text-amber-300">{t(lang, 'offlineQueue')}: {queue.length}</span>
            <button
              type="button"
              onClick={syncOfflineQueue}
              className="flex items-center gap-1 rounded-lg bg-emerald-500/20 px-3 py-1 font-mono text-[10px] text-emerald-200"
            >
              <RefreshCw className="h-3 w-3" /> {t(lang, 'syncNow')}
            </button>
          </div>
        )}

        {statusMsg && <div className="rounded-xl border border-emerald-400/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">{statusMsg}</div>}

        <section className="glass-panel p-4 space-y-3">
          <label className="block font-mono text-[10px] text-slate-400">ASSIGNED / PRIORITY ALERTS</label>
          <select
            value={selectedId ?? ''}
            onChange={(e) => setSelectedId(Number(e.target.value))}
            className="w-full rounded-xl border border-white/15 bg-black/60 p-2.5 text-sm text-white"
          >
            {alerts.map((a) => (
              <option key={a.id} value={a.id}>
                #{a.id} · {a.type.toUpperCase()} · Score {Math.round(a.priority_score)} ({a.status})
              </option>
            ))}
          </select>

          {coords && (
            <a
              href={`https://www.google.com/maps/dir/?api=1&destination=${coords[1]},${coords[0]}`}
              target="_blank"
              rel="noreferrer"
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-cyan-500/20 border border-cyan-400/40 py-3 font-mono text-xs font-semibold text-cyan-200"
            >
              <Navigation className="h-4 w-4" /> {t(lang, 'navigate')} ({coords[1].toFixed(4)}, {coords[0].toFixed(4)})
            </a>
          )}

          <div className="space-y-2 pt-2">
            <label className="block font-mono text-[10px] text-slate-400">CAUSE / कारण</label>
            <select
              value={cause}
              onChange={(e) => setCause(e.target.value)}
              className="w-full rounded-xl border border-white/15 bg-black/60 p-2.5 text-xs text-white"
            >
              <option value="felling">Illegal Felling / अवैध कटान</option>
              <option value="fire">Forest Fire / वनाग्नि</option>
              <option value="landslide">Landslide / भूस्खलन</option>
              <option value="agri_clearing">Agri Clearing / कृषि सफाई</option>
              <option value="other">Other / अन्य</option>
            </select>

            <label className="block font-mono text-[10px] text-slate-400">FIELD PHOTO (GPS EXIF)</label>
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-white/20 p-3 text-xs text-slate-300">
              <Camera className="h-4 w-4 text-emerald-300" />
              <span>{photoFile ? photoFile.name : 'Capture / Attach Geo-tagged Photo'}</span>
              <input type="file" accept="image/*" capture="environment" className="hidden" onChange={(e) => setPhotoFile(e.target.files?.[0] ?? null)} />
            </label>

            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Field observations / क्षेत्रीय टिप्पणी..."
              className="w-full rounded-xl border border-white/15 bg-black/60 p-2.5 text-xs text-white"
            />
          </div>

          <div className="grid grid-cols-2 gap-2.5 pt-2">
            <button
              type="button"
              onClick={() => submitVerdict('verified_true')}
              className="flex items-center justify-center gap-1.5 rounded-xl bg-emerald-500 py-3 text-xs font-bold text-black"
            >
              <CheckCircle2 className="h-4 w-4" /> {t(lang, 'verifyTrue')}
            </button>
            <button
              type="button"
              onClick={() => submitVerdict('verified_false')}
              className="flex items-center justify-center gap-1.5 rounded-xl bg-red-500/85 py-3 text-xs font-bold text-white"
            >
              <XCircle className="h-4 w-4" /> {t(lang, 'falseAlarm')}
            </button>
          </div>
          <p className="flex items-center gap-1 text-[10px] text-slate-400">
            <MapPin className="h-3 w-3" /> Works offline: submissions queue locally until connection returns.
          </p>
        </section>
      </div>
    </main>
  );
}
