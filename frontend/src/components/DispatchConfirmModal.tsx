'use client';

import { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { Bell, CheckCircle2, PhoneCall, Send, UserCheck, X } from 'lucide-react';
import { api, type AlertItem } from '@/lib/api';
import { UTTARAKHAND_CONTACTS, extractCoords, findNearestSettlement } from '@/data/uttarakhand';
import { useHimVanStore } from '@/lib/store';

interface DispatchConfirmModalProps {
  open: boolean;
  mode: 'alert' | 'call';
  alert: AlertItem | null;
  onClose: () => void;
  onDispatched: (summary: string) => void;
}

export default function DispatchConfirmModal({
  open,
  mode,
  alert,
  onClose,
  onDispatched,
}: DispatchConfirmModalProps) {
  const { token, lang } = useHimVanStore();
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sentInfo, setSentInfo] = useState<string | null>(null);

  useEffect(() => {
    if (!open || !alert) return;
    setError(null);
    setSentInfo(null);
    const coords = extractCoords(alert.geom);
    const nearest = coords ? findNearestSettlement(coords[1], coords[0]) : null;
    const coordText = coords ? `${coords[1].toFixed(4)}°N, ${coords[0].toFixed(4)}°E` : 'Uttarakhand sector';
    const proximityText = nearest
      ? `${nearest.distanceKm} km from ${nearest.settlement.name} (${nearest.settlement.district}, pop ~${nearest.settlement.population.toLocaleString()})`
      : 'proximity unknown';

    if (lang === 'hi') {
      setMessage(
        `[हिमवन वॉच] ${mode === 'call' ? 'त्वरित कॉल ब्रीफिंग' : 'आपातकालीन अलर्ट'} #${alert.id}: ${alert.type.toUpperCase()} (${coordText}), ${proximityText}। स्कोर ${Math.round(alert.priority_score)}/100। कृपया तत्काल क्षेत्रीय पुष्टि करें।`,
      );
    } else {
      setMessage(
        `[HIMVAN WATCH] ${mode === 'call' ? 'URGENT VOICE DISPATCH' : 'PRIORITY ALERT'} #${alert.id}: ${alert.type.toUpperCase()} at ${coordText}, ${proximityText}. Score ${Math.round(alert.priority_score)}/100 (${alert.confidence ?? 'high'} conf). Immediate field verification requested.`,
      );
    }
  }, [open, alert, mode, lang]);

  const contact = UTTARAKHAND_CONTACTS[selectedIdx] ?? UTTARAKHAND_CONTACTS[0];

  const handleConfirm = async () => {
    if (!alert) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.dispatchAction(alert.id, mode, contact.name, contact.phone, message, token);
      const confirmation =
        mode === 'call'
          ? `Voice call bridged to ${contact.name} (${contact.phone}) via ${res.channel}`
          : `SMS & App alert sent to ${contact.name} (${contact.phone}) via ${res.channel}`;
      setSentInfo(confirmation);
      onDispatched(confirmation);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Dispatch failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <AnimatePresence>
      {open && alert && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.16 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm"
          onClick={onClose}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.96, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 10 }}
            transition={{ duration: 0.18 }}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-md rounded-2xl border border-emerald-400/25 bg-[#07140f]/95 p-5 shadow-[0_24px_64px_rgba(0,0,0,0.75)] backdrop-blur-xl"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <div
                  className={`flex h-9 w-9 items-center justify-center rounded-xl ${
                    mode === 'call'
                      ? 'bg-[#ff5a1f]/20 text-[#ff5a1f] ring-1 ring-[#ff5a1f]/40'
                      : 'bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-400/40'
                  }`}
                >
                  {mode === 'call' ? <PhoneCall className="h-4 w-4" /> : <Bell className="h-4 w-4" />}
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-white">
                    {mode === 'call' ? 'Call Responsible Forest Officer' : 'Send Emergency Field Alert'}
                  </h3>
                  <p className="font-mono text-[11px] text-emerald-200/65">
                    Alert #{alert.id} · Twilio-ready SMS / Voice Hook
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close dispatch modal"
                className="rounded-lg p-1 text-emerald-200/60 hover:bg-emerald-500/15 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4">
              <p className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-emerald-300/75">
                Select Uttarakhand Contact
              </p>
              <div className="max-h-44 space-y-1.5 overflow-y-auto pr-1">
                {UTTARAKHAND_CONTACTS.map((c, idx) => (
                  <button
                    key={`${c.name}-${c.phone}`}
                    type="button"
                    onClick={() => setSelectedIdx(idx)}
                    className={`flex w-full items-center justify-between rounded-xl border px-3 py-2 text-left transition ${
                      idx === selectedIdx
                        ? 'border-emerald-400/50 bg-emerald-500/15 text-white'
                        : 'border-emerald-400/10 bg-[#0b1d15]/60 text-emerald-100/80 hover:border-emerald-400/30'
                    }`}
                  >
                    <div className="min-w-0">
                      <p className="flex items-center gap-1.5 truncate text-xs font-semibold">
                        <UserCheck className="h-3.5 w-3.5 shrink-0 text-emerald-300" />
                        {c.name}
                      </p>
                      <p className="truncate text-[11px] text-emerald-200/65">
                        {c.role} · {c.division}
                      </p>
                    </div>
                    <span className="ml-2 shrink-0 font-mono text-[11px] text-emerald-300">{c.phone}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-4">
              <label className="mb-1.5 block text-[11px] font-medium uppercase tracking-wider text-emerald-300/75">
                Pre-filled Dispatch Message
              </label>
              <textarea
                rows={3}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                className="w-full rounded-xl border border-emerald-400/20 bg-[#040c09]/90 p-2.5 text-xs leading-relaxed text-emerald-50 focus:border-emerald-400/50 focus:outline-none"
              />
            </div>

            {error && (
              <p className="mt-2 rounded-lg border border-red-400/30 bg-red-500/10 px-2.5 py-1.5 text-xs text-red-200">
                {error}
              </p>
            )}

            {sentInfo && (
              <div className="mt-2.5 flex items-center gap-2 rounded-xl border border-emerald-400/35 bg-emerald-500/15 px-3 py-2 text-xs text-emerald-200">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-300" />
                <span>{sentInfo}</span>
              </div>
            )}

            <div className="mt-4 flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl border border-emerald-400/20 px-3.5 py-2 text-xs font-medium text-emerald-200 hover:bg-emerald-500/10"
              >
                {sentInfo ? 'Done' : 'Cancel'}
              </button>
              {!sentInfo && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleConfirm}
                  className={`flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition disabled:opacity-60 ${
                    mode === 'call'
                      ? 'bg-[#ff5a1f] text-white hover:bg-[#ff703d]'
                      : 'bg-emerald-400 text-black hover:bg-emerald-300'
                  }`}
                >
                  {mode === 'call' ? <PhoneCall className="h-3.5 w-3.5" /> : <Send className="h-3.5 w-3.5" />}
                  {busy ? 'Dispatching…' : mode === 'call' ? `Call ${contact.name}` : `Send Alert to ${contact.name}`}
                </button>
              )}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
