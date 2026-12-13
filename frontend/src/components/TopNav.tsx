'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useState } from 'react';
import { Languages, LogIn, LogOut, ShieldCheck } from 'lucide-react';
import { api } from '@/lib/api';
import { useHimVanStore } from '@/lib/store';
import { t } from '@/lib/i18n';

interface TopNavProps {
  kpis?: Record<string, unknown> | null;
}

export default function TopNav({ kpis }: TopNavProps) {
  const pathname = usePathname();
  const { lang, toggleLang, user, setAuth } = useHimVanStore();
  const [loginOpen, setLoginOpen] = useState(false);
  const [email, setEmail] = useState('officer@demo');
  const [password, setPassword] = useState('demo1234');
  const [loginErr, setLoginErr] = useState<string | null>(null);

  const demoMode = Boolean(kpis?.demo_mode ?? true);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginErr(null);
    try {
      const res = await api.login(email, password);
      setAuth(res.access_token, res.user);
      setLoginOpen(false);
    } catch (err) {
      setLoginErr(err instanceof Error ? err.message : 'Login failed');
    }
  };

  const navLinks = [
    { href: '/dashboard', label: t(lang, 'dashboard') },
    { href: '/analytics', label: t(lang, 'analytics') },
    { href: '/field', label: t(lang, 'fieldApp') },
    { href: '/admin', label: t(lang, 'admin') },
    { href: '/credits', label: t(lang, 'credits') },
  ];

  return (
    <header className="glass-panel fixed left-3 right-3 top-3 z-40 flex flex-wrap items-center justify-between gap-2 px-3.5 py-2 text-xs shadow-xl">
      <div className="flex items-center gap-3">
        <Link href="/" className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]" />
          <span className="font-mono text-xs font-bold tracking-[0.18em] text-white">
            {t(lang, 'appTitle')}
          </span>
        </Link>
        <span
          className={`rounded-full px-2 py-0.5 font-mono text-[9px] font-semibold tracking-wider border ${
            demoMode
              ? 'border-amber-400/40 bg-amber-500/15 text-amber-300'
              : 'border-emerald-400/40 bg-emerald-500/15 text-emerald-300'
          }`}
        >
          {demoMode ? t(lang, 'demoMode') : t(lang, 'liveMode')}
        </span>

        {kpis && (
          <div className="hidden xl:flex items-center gap-4 border-l border-white/10 pl-3 font-mono text-[10px]">
            <div>
              <span className="text-slate-400">{t(lang, 'activeFires')}: </span>
              <span className="font-semibold text-[#ff6b2c]">{String(kpis.active_fires ?? 0)}</span>
            </div>
            <div>
              <span className="text-slate-400">{t(lang, 'newAlerts24h')}: </span>
              <span className="font-semibold text-amber-300">{String(kpis.new_alerts_24h ?? 0)}</span>
            </div>
            <div>
              <span className="text-slate-400">{t(lang, 'suspectedLoss30d')}: </span>
              <span className="font-semibold text-cyan-300">{String(kpis.suspected_loss_ha_30d ?? 0)} ha</span>
            </div>
            <div>
              <span className="text-slate-400">{t(lang, 'verifiedRate')}: </span>
              <span className="font-semibold text-emerald-300">
                {kpis.verified_true_rate != null ? `${Math.round(Number(kpis.verified_true_rate) * 100)}%` : '—'}
              </span>
            </div>
          </div>
        )}
      </div>

      <nav className="flex items-center gap-1.5">
        {navLinks.map((n) => (
          <Link
            key={n.href}
            href={n.href}
            className={`rounded-lg px-2.5 py-1.5 font-mono text-[10px] transition-colors ${
              pathname === n.href
                ? 'bg-emerald-500/20 text-emerald-200 border border-emerald-400/30'
                : 'text-slate-300 hover:bg-white/10'
            }`}
          >
            {n.label}
          </Link>
        ))}

        <button
          type="button"
          onClick={toggleLang}
          aria-label="Toggle Hindi or English"
          className="flex items-center gap-1 rounded-lg border border-white/15 px-2 py-1.5 font-mono text-[10px] text-cyan-200 hover:bg-white/10"
        >
          <Languages className="h-3.5 w-3.5" />
          {lang.toUpperCase()}
        </button>

        {user ? (
          <div className="flex items-center gap-1.5 rounded-lg border border-emerald-400/30 bg-emerald-500/10 px-2.5 py-1 font-mono text-[10px] text-emerald-200">
            <ShieldCheck className="h-3.5 w-3.5" />
            <span>{user.role}</span>
            <button type="button" onClick={() => setAuth(null, null)} aria-label="Log out" className="ml-1 text-slate-400 hover:text-white">
              <LogOut className="h-3 w-3" />
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setLoginOpen((v) => !v)}
            className="flex items-center gap-1 rounded-lg border border-white/15 px-2.5 py-1.5 font-mono text-[10px] text-slate-200 hover:bg-white/10"
          >
            <LogIn className="h-3.5 w-3.5" /> Sign In
          </button>
        )}
      </nav>

      {loginOpen && (
        <form
          onSubmit={handleLogin}
          className="glass-panel absolute right-3 top-14 z-50 w-72 p-4 space-y-3 shadow-2xl"
        >
          <p className="font-mono text-[11px] font-semibold text-white">Sign In (Demo Accounts)</p>
          <div className="flex flex-wrap gap-1.5">
            {['officer@demo', 'ranger@demo', 'admin@demo'].map((em) => (
              <button
                key={em}
                type="button"
                onClick={() => { setEmail(em); setPassword('demo1234'); }}
                className="rounded border border-white/15 px-2 py-0.5 font-mono text-[9px] text-cyan-200 hover:bg-white/10"
              >
                {em}
              </button>
            ))}
          </div>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg border border-white/15 bg-black/50 px-2.5 py-1.5 text-xs text-white"
            placeholder="Email"
          />
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg border border-white/15 bg-black/50 px-2.5 py-1.5 text-xs text-white"
            placeholder="Password"
          />
          {loginErr && <p className="text-[11px] text-red-300">{loginErr}</p>}
          <button
            type="submit"
            className="w-full rounded-lg bg-emerald-500/80 py-1.5 font-mono text-xs font-semibold text-black hover:bg-emerald-400"
          >
            Login
          </button>
        </form>
      )}
    </header>
  );
}
