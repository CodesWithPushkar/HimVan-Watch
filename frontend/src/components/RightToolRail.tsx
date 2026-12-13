'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { AnimatePresence, motion } from 'framer-motion';
import {
  BarChart3,
  BellRing,
  Cpu,
  Database,
  Download,
  FileSpreadsheet,
  Flame,
  Languages,
  LogIn,
  LogOut,
  MapPin,
  Moon,
  Settings,
  ShieldCheck,
  Smartphone,
  Sprout,
  Sun,
  Trees,
  X,
} from 'lucide-react';
import { api, type AlertItem } from '@/lib/api';
import { extractCoords, findNearestSettlement } from '@/data/uttarakhand';
import { useHimVanStore } from '@/lib/store';

interface RightToolRailProps {
  alerts: AlertItem[];
  unreadCount: number;
  onSelectAlert: (alert: AlertItem) => void;
  onExportGeoJson: () => void;
  onExportCsv: () => void;
}

export default function RightToolRail({
  alerts,
  unreadCount,
  onSelectAlert,
  onExportGeoJson,
  onExportCsv,
}: RightToolRailProps) {
  const router = useRouter();
  const {
    lang,
    toggleLang,
    user,
    setAuth,
    activeRightPanel,
    toggleRightPanel,
    setActiveRightPanel,
    lowGraphics,
    setLowGraphics,
    dayNight,
    setDayNight,
    proximityRadiusKm,
    setProximityRadiusKm,
  } = useHimVanStore();

  const [email, setEmail] = useState('officer@demo');
  const [password, setPassword] = useState('demo1234');
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);

  const doLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthBusy(true);
    setAuthError(null);
    try {
      const res = await api.login(email, password);
      setAuth(res.access_token, res.user);
      setActiveRightPanel(null);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Sign in failed');
    } finally {
      setAuthBusy(false);
    }
  };

  const navItems = [
    {
      id: 'alerts',
      label: 'Alerts Queue',
      shortcut: 'A',
      icon: BellRing,
      badge: unreadCount,
      active: activeRightPanel === 'alerts',
      onClick: () => toggleRightPanel('alerts'),
    },
    {
      id: 'analytics',
      label: 'Analytics',
      icon: BarChart3,
      active: false,
      onClick: () => router.push('/analytics'),
    },
    {
      id: 'field',
      label: 'Field PWA',
      icon: Smartphone,
      active: false,
      onClick: () => router.push('/field'),
    },
    {
      id: 'export',
      label: 'Reports / Export',
      icon: Download,
      active: activeRightPanel === 'export',
      onClick: () => toggleRightPanel('export'),
    },
    {
      id: 'credits',
      label: 'Data & Credits',
      icon: Database,
      active: false,
      onClick: () => router.push('/credits'),
    },
    {
      id: 'admin',
      label: 'Admin Console',
      icon: ShieldCheck,
      active: false,
      onClick: () => router.push('/admin'),
    },
    {
      id: 'lang',
      label: `Language (${lang.toUpperCase()})`,
      icon: Languages,
      active: false,
      onClick: toggleLang,
    },
    {
      id: 'settings',
      label: 'Settings',
      icon: Settings,
      active: activeRightPanel === 'settings',
      onClick: () => toggleRightPanel('settings'),
    },
    {
      id: 'profile',
      label: user ? `${user.name} (${user.role})` : 'Sign In',
      icon: user ? LogOut : LogIn,
      active: activeRightPanel === 'profile',
      onClick: () => toggleRightPanel('profile'),
    },
  ];

  return (
    <>
      {/* Desktop slim vertical rail (~54px) */}
      <nav
        aria-label="Secondary actions"
        className="fixed right-3.5 top-1/2 z-30 hidden -translate-y-1/2 flex-col gap-1 rounded-2xl border border-emerald-400/20 bg-[#07130e]/80 p-1.5 shadow-[0_12px_40px_rgba(0,0,0,0.55)] backdrop-blur-xl md:flex"
      >
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.id} className="group relative">
              <button
                type="button"
                onClick={item.onClick}
                aria-label={item.label}
                aria-pressed={item.active}
                className={`relative flex h-10 w-10 items-center justify-center rounded-xl transition duration-150 ${
                  item.active
                    ? 'bg-emerald-400 text-black shadow-[0_0_16px_rgba(52,211,153,0.45)]'
                    : 'text-emerald-100/75 hover:bg-emerald-500/15 hover:text-emerald-100'
                }`}
              >
                <Icon className="h-[18px] w-[18px]" />
                {typeof item.badge === 'number' && item.badge > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#ff5a1f] px-1 font-mono text-[10px] font-bold text-white shadow">
                    {item.badge > 99 ? '99+' : item.badge}
                  </span>
                )}
              </button>
              {/* Left-side hover tooltip */}
              <div className="pointer-events-none absolute right-[calc(100%+10px)] top-1/2 -translate-y-1/2 whitespace-nowrap rounded-lg border border-emerald-400/20 bg-[#06100c]/95 px-2.5 py-1 text-[11px] font-medium text-emerald-100 opacity-0 shadow-xl transition duration-150 group-hover:opacity-100">
                {item.label}
                {item.shortcut && (
                  <span className="ml-1.5 rounded bg-emerald-500/20 px-1 font-mono text-[10px] text-emerald-300">
                    {item.shortcut}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </nav>

      {/* Slide-in Drawer / Flyout beside right rail (never >1 open) */}
      <AnimatePresence>
        {activeRightPanel && (
          <motion.section
            key={activeRightPanel}
            initial={{ opacity: 0, x: 14 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 12 }}
            transition={{ duration: 0.18 }}
            className="fixed bottom-[118px] left-3 right-3 z-35 mx-auto flex max-h-[52dvh] w-[min(340px,calc(100vw-24px))] flex-col overflow-hidden rounded-2xl border border-emerald-400/25 bg-[#07140f]/94 p-4 shadow-[0_20px_60px_rgba(0,0,0,0.75)] backdrop-blur-xl md:bottom-auto md:left-auto md:right-[76px] md:top-16 md:mx-0 md:max-h-[calc(100dvh-132px)]"
          >
            <div className="mb-3 flex items-center justify-between border-b border-emerald-400/15 pb-2.5">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-emerald-200">
                  {activeRightPanel === 'alerts'
                    ? `Priority Alerts (${alerts.length})`
                    : activeRightPanel === 'export'
                      ? 'Reports & Export'
                      : activeRightPanel === 'settings'
                        ? 'Command Settings'
                        : user
                          ? 'Officer Profile'
                          : 'Sign In'}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setActiveRightPanel(null)}
                aria-label="Close drawer"
                className="rounded-lg p-1 text-emerald-200/60 hover:bg-emerald-500/15 hover:text-white"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>

            {activeRightPanel === 'alerts' && (
              <div className="flex-1 space-y-2 overflow-y-auto pr-1">
                {alerts.length === 0 ? (
                  <p className="py-6 text-center text-xs text-emerald-200/60">
                    No alerts match active filters.
                  </p>
                ) : (
                  alerts.map((a) => {
                    const coords = extractCoords(a.geom);
                    const nearest = coords ? findNearestSettlement(coords[1], coords[0]) : null;
                    return (
                      <button
                        key={a.id}
                        type="button"
                        onClick={() => onSelectAlert(a)}
                        className="w-full rounded-xl border border-emerald-400/15 bg-[#0b1d15]/75 p-2.5 text-left transition hover:border-emerald-400/45 hover:bg-emerald-500/15"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="flex items-center gap-1.5 text-xs font-semibold text-white">
                            {a.type === 'fire' ? (
                              <Flame className="h-3.5 w-3.5 text-[#ff5a1f]" />
                            ) : a.type === 'regen' ? (
                              <Sprout className="h-3.5 w-3.5 text-emerald-300" />
                            ) : (
                              <Trees className="h-3.5 w-3.5 text-amber-300" />
                            )}
                            {a.type.toUpperCase()} <span className="font-mono text-emerald-200/80">#{a.id}</span>
                          </span>
                          <span
                            className={`rounded-md px-1.5 py-0.5 font-mono text-[11px] font-bold ${
                              a.type === 'fire'
                                ? 'bg-[#ff5a1f]/20 text-[#ff7340]'
                                : 'bg-emerald-500/20 text-emerald-300'
                            }`}
                          >
                            {Math.round(a.priority_score)}
                          </span>
                        </div>
                        {nearest && (
                          <p className="mt-1 flex items-center gap-1 text-[11px] text-emerald-200/75">
                            <MapPin className="h-3 w-3 shrink-0 text-emerald-300/70" />
                            <span className="truncate">
                              <span className="font-mono">{nearest.distanceKm} km</span> from {nearest.settlement.name}
                            </span>
                          </p>
                        )}
                        <div className="mt-1.5 flex items-center justify-between font-mono text-[10px] text-emerald-200/55">
                          <span>Status: {a.status}</span>
                          <span>{a.area_ha ? `${a.area_ha.toFixed(2)} ha` : a.confidence ?? 'high'}</span>
                        </div>
                      </button>
                    );
                  })
                )}
              </div>
            )}

            {activeRightPanel === 'export' && (
              <div className="space-y-2.5 text-xs">
                <p className="text-emerald-100/80">
                  Export filtered Uttarakhand alerts, nearest-village proximity metrics, and incident status.
                </p>
                <button
                  type="button"
                  onClick={onExportGeoJson}
                  className="flex w-full items-center justify-between rounded-xl border border-emerald-400/25 bg-[#0b1d15]/80 px-3 py-2.5 text-left hover:bg-emerald-500/15"
                >
                  <div>
                    <p className="font-semibold text-white">Download GeoJSON Bundle</p>
                    <p className="text-[11px] text-emerald-200/60">QGIS / Bhuvan / GIS-ready vector layer</p>
                  </div>
                  <Download className="h-4 w-4 text-emerald-300" />
                </button>
                <button
                  type="button"
                  onClick={onExportCsv}
                  className="flex w-full items-center justify-between rounded-xl border border-emerald-400/25 bg-[#0b1d15]/80 px-3 py-2.5 text-left hover:bg-emerald-500/15"
                >
                  <div>
                    <p className="font-semibold text-white">Download Incident CSV</p>
                    <p className="text-[11px] text-emerald-200/60">Spreadsheet report with coordinates &amp; risk</p>
                  </div>
                  <FileSpreadsheet className="h-4 w-4 text-emerald-300" />
                </button>
              </div>
            )}

            {activeRightPanel === 'settings' && (
              <div className="space-y-3 text-xs">
                <label className="flex cursor-pointer items-center justify-between rounded-xl border border-emerald-400/15 bg-[#0b1d15]/75 px-3 py-2.5">
                  <span className="flex items-center gap-2">
                    <Cpu className="h-4 w-4 text-emerald-300" />
                    <div>
                      <p className="font-medium text-white">Low Graphics Mode</p>
                      <p className="text-[10px] text-emerald-200/55">Disables fire pulse animation for 60fps</p>
                    </div>
                  </span>
                  <input
                    type="checkbox"
                    checked={lowGraphics}
                    onChange={(e) => setLowGraphics(e.target.checked)}
                    className="h-4 w-4 accent-emerald-400"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between rounded-xl border border-emerald-400/15 bg-[#0b1d15]/75 px-3 py-2.5">
                  <span className="flex items-center gap-2">
                    {dayNight ? (
                      <Moon className="h-4 w-4 text-sky-300" />
                    ) : (
                      <Sun className="h-4 w-4 text-amber-300" />
                    )}
                    <div>
                      <p className="font-medium text-white">Night Atmosphere</p>
                      <p className="text-[10px] text-emerald-200/55">Toggle dusk/night thermal lighting</p>
                    </div>
                  </span>
                  <input
                    type="checkbox"
                    checked={dayNight}
                    onChange={(e) => setDayNight(e.target.checked)}
                    className="h-4 w-4 accent-emerald-400"
                  />
                </label>

                <div className="rounded-xl border border-emerald-400/15 bg-[#0b1d15]/75 p-3">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-white">Village Proximity Alert Radius</span>
                    <span className="font-mono text-emerald-300">{proximityRadiusKm.toFixed(1)} km</span>
                  </div>
                  <input
                    type="range"
                    min={0.5}
                    max={5}
                    step={0.5}
                    value={proximityRadiusKm}
                    onChange={(e) => setProximityRadiusKm(Number(e.target.value))}
                    className="mt-2 h-1.5 w-full accent-[#ff5a1f]"
                  />
                </div>
              </div>
            )}

            {activeRightPanel === 'profile' && (
              <div className="text-xs">
                {user ? (
                  <div className="space-y-3">
                    <div className="rounded-xl border border-emerald-400/20 bg-[#0b1d15]/80 p-3">
                      <p className="font-semibold text-white">{user.name}</p>
                      <p className="font-mono text-[11px] text-emerald-300">{user.email}</p>
                      <p className="mt-1 text-[11px] uppercase tracking-wider text-emerald-200/65">
                        Role: {user.role}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setAuth(null, null);
                        setActiveRightPanel(null);
                      }}
                      className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-red-400/30 bg-red-500/10 py-2 font-medium text-red-200 hover:bg-red-500/20"
                    >
                      <LogOut className="h-3.5 w-3.5" /> Sign Out
                    </button>
                  </div>
                ) : (
                  <form onSubmit={doLogin} className="space-y-2.5">
                    <div>
                      <label className="mb-1 block text-[11px] text-emerald-200/70">Email</label>
                      <input
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        required
                        className="w-full rounded-xl border border-emerald-400/20 bg-[#040c09] px-3 py-2 text-xs text-white focus:border-emerald-400/50 focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] text-emerald-200/70">Password</label>
                      <input
                        type="password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        required
                        className="w-full rounded-xl border border-emerald-400/20 bg-[#040c09] px-3 py-2 text-xs text-white focus:border-emerald-400/50 focus:outline-none"
                      />
                    </div>
                    {authError && <p className="text-[11px] text-red-300">{authError}</p>}
                    <button
                      type="submit"
                      disabled={authBusy}
                      className="w-full rounded-xl bg-emerald-400 py-2 text-xs font-semibold text-black hover:bg-emerald-300 disabled:opacity-50"
                    >
                      {authBusy ? 'Authenticating…' : 'Sign In (Demo Officer)'}
                    </button>
                    <p className="text-center font-mono text-[10px] text-emerald-200/50">
                      Demo: officer@demo / demo1234
                    </p>
                  </form>
                )}
              </div>
            )}
          </motion.section>
        )}
      </AnimatePresence>
    </>
  );
}
