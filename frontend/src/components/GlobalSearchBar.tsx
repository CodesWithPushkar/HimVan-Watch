'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { Flame, MapPin, Mountain, Search, Trees, X } from 'lucide-react';
import type { AlertItem } from '@/lib/api';
import { UTTARAKHAND_SETTLEMENTS, extractCoords } from '@/data/uttarakhand';

interface GlobalSearchBarProps {
  alerts: AlertItem[];
  onFlyTo: (lng: number, lat: number, zoom?: number) => void;
  onSelectAlert: (alertId: number) => void;
}

interface SearchHit {
  key: string;
  label: string;
  sublabel: string;
  kind: 'alert' | 'settlement' | 'remote';
  lat: number;
  lon: number;
  zoom: number;
  alertId?: number;
}

export default function GlobalSearchBar({ alerts, onFlyTo, onSelectAlert }: GlobalSearchBarProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const [focused, setFocused] = useState(false);
  const [remoteHits, setRemoteHits] = useState<SearchHit[]>([]);
  const [loadingRemote, setLoadingRemote] = useState(false);

  // `/` focuses search, `Esc` blurs & clears dropdown
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const activeTag = (document.activeElement as HTMLElement | null)?.tagName;
      if (e.key === '/' && activeTag !== 'INPUT' && activeTag !== 'TEXTAREA' && activeTag !== 'SELECT') {
        e.preventDefault();
        inputRef.current?.focus();
        setFocused(true);
      } else if (e.key === 'Escape' && document.activeElement === inputRef.current) {
        inputRef.current?.blur();
        setFocused(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const localHits = useMemo<SearchHit[]>(() => {
    const q = query.trim().toLowerCase().replace(/^#/, '');
    if (!q) return [];
    const results: SearchHit[] = [];

    for (const a of alerts) {
      const coords = extractCoords(a.geom);
      if (!coords) continue;
      const matchId = String(a.id).includes(q);
      const matchType = a.type.toLowerCase().includes(q) || a.reasons.some((r) => r.toLowerCase().includes(q));
      if (matchId || matchType) {
        results.push({
          key: `alert-${a.id}`,
          label: `${a.type === 'fire' ? 'Fire Alert' : a.type === 'regen' ? 'Regen Site' : 'Felling'} #${a.id}`,
          sublabel: `Score ${Math.round(a.priority_score)} · ${a.status}`,
          kind: 'alert',
          lat: coords[1],
          lon: coords[0],
          zoom: 12.6,
          alertId: a.id,
        });
      }
      if (results.length >= 4) break;
    }

    for (const s of UTTARAKHAND_SETTLEMENTS) {
      if (s.name.toLowerCase().includes(q) || s.district.toLowerCase().includes(q)) {
        results.push({
          key: `town-${s.name}-${s.district}`,
          label: s.name,
          sublabel: `${s.district} · ${s.kind} · pop ${s.population.toLocaleString()}`,
          kind: 'settlement',
          lat: s.lat,
          lon: s.lon,
          zoom: s.kind === 'town' ? 11.4 : 12.2,
        });
      }
      if (results.length >= 8) break;
    }

    return results;
  }, [alerts, query]);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 3) {
      setRemoteHits([]);
      return;
    }
    const timer = window.setTimeout(async () => {
      setLoadingRemote(true);
      try {
        const res = await fetch(`/api/geosearch?q=${encodeURIComponent(trimmed)}`);
        if (!res.ok) return;
        const data = (await res.json()) as {
          results?: Array<{ name: string; label?: string; lat: number; lon: number; district?: string }>;
        };
        const mapped: SearchHit[] = (data.results ?? []).slice(0, 4).map((item, i) => ({
          key: `remote-${i}-${item.lat}-${item.lon}`,
          label: item.name,
          sublabel: item.label || item.district || 'Uttarakhand',
          kind: 'remote',
          lat: item.lat,
          lon: item.lon,
          zoom: 12.2,
        }));
        setRemoteHits(mapped);
      } catch {
        // Offline or unreachable fallback
      } finally {
        setLoadingRemote(false);
      }
    }, 280);
    return () => window.clearTimeout(timer);
  }, [query]);

  const combinedHits = useMemo(() => {
    const seen = new Set(localHits.map((h) => h.label.toLowerCase()));
    return [...localHits, ...remoteHits.filter((r) => !seen.has(r.label.toLowerCase()))].slice(0, 8);
  }, [localHits, remoteHits]);

  const pickHit = (hit: SearchHit) => {
    onFlyTo(hit.lon, hit.lat, hit.zoom);
    if (hit.alertId) onSelectAlert(hit.alertId);
    setFocused(false);
    setQuery(hit.label);
  };

  return (
    <div className="relative flex items-center gap-2 rounded-2xl border border-emerald-400/20 bg-[#07130e]/80 px-2.5 py-1.5 shadow-[0_8px_32px_rgba(0,0,0,0.5)] backdrop-blur-xl">
      {/* Tiny brand mark */}
      <div
        className="flex h-7 w-7 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-400/25 to-emerald-600/10 ring-1 ring-emerald-400/35"
        title="HimVan Watch — Uttarakhand"
      >
        <Mountain className="h-3.5 w-3.5 text-emerald-300" />
      </div>

      <span className="hidden font-semibold tracking-wide text-emerald-50 sm:inline text-xs">
        HIMVAN
      </span>

      <div className="mx-0.5 hidden h-4 w-px bg-emerald-400/20 sm:block" />

      {/* Search field */}
      <div className="relative flex items-center">
        <Search className="pointer-events-none h-3.5 w-3.5 text-emerald-300/70" />
        <input
          ref={inputRef}
          type="text"
          value={query}
          onFocus={() => setFocused(true)}
          onBlur={() => window.setTimeout(() => setFocused(false), 160)}
          onChange={(e) => {
            setQuery(e.target.value);
            setFocused(true);
          }}
          placeholder="Search places, villages, #ID…"
          aria-label="Global search"
          className="w-[140px] bg-transparent pl-2 pr-6 text-xs text-emerald-50 placeholder:text-emerald-200/45 focus:outline-none sm:w-[215px]"
        />
        {query ? (
          <button
            type="button"
            onClick={() => {
              setQuery('');
              inputRef.current?.focus();
            }}
            aria-label="Clear search"
            className="absolute right-0.5 rounded p-0.5 text-emerald-200/50 hover:text-emerald-100"
          >
            <X className="h-3 w-3" />
          </button>
        ) : (
          <kbd className="pointer-events-none hidden rounded border border-emerald-400/20 bg-emerald-950/60 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300/75 sm:inline">
            /
          </kbd>
        )}
      </div>

      {/* Results popover */}
      {focused && query.trim().length > 0 && (
        <div className="absolute left-0 top-[calc(100%+8px)] z-50 w-[min(340px,calc(100vw-24px))] overflow-hidden rounded-2xl border border-emerald-400/25 bg-[#07130e]/95 p-1.5 shadow-2xl backdrop-blur-xl">
          {combinedHits.length === 0 ? (
            <div className="px-3 py-2.5 text-xs text-emerald-200/60">
              {loadingRemote ? 'Searching Uttarakhand…' : 'No matching villages, towns, or alert IDs.'}
            </div>
          ) : (
            <ul className="max-h-64 space-y-0.5 overflow-y-auto">
              {combinedHits.map((hit) => (
                <li key={hit.key}>
                  <button
                    type="button"
                    onMouseDown={(e) => {
                      e.preventDefault();
                      pickHit(hit);
                    }}
                    className="flex w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left transition hover:bg-emerald-500/15"
                  >
                    {hit.kind === 'alert' ? (
                      hit.label.startsWith('Fire') ? (
                        <Flame className="h-3.5 w-3.5 shrink-0 text-[#ff5a1f]" />
                      ) : (
                        <Trees className="h-3.5 w-3.5 shrink-0 text-amber-300" />
                      )
                    ) : (
                      <MapPin className="h-3.5 w-3.5 shrink-0 text-emerald-300" />
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-medium text-emerald-50">{hit.label}</p>
                      <p className="truncate font-mono text-[10px] text-emerald-200/60">{hit.sublabel}</p>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
