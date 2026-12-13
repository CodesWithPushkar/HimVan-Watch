'use client';

import { useState } from 'react';

interface BeforeAfterSwipeProps {
  alertId: number;
  preLabel?: string;
  postLabel?: string;
  cause?: string;
}

export default function BeforeAfterSwipe({
  alertId,
  preLabel = 'Pre-disturbance (S2 Baseline)',
  postLabel = 'Post-disturbance (Latest S2/S1)',
  cause = 'felling',
}: BeforeAfterSwipeProps) {
  const [splitPct, setSplitPct] = useState(50);

  return (
    <div className="space-y-3">
      <div className="relative h-56 w-full overflow-hidden rounded-xl border border-white/10 bg-[#081510] select-none">
        {/* BEFORE layer (healthy dense canopy) */}
        <div
          className="absolute inset-0"
          style={{
            background:
              'radial-gradient(circle at 35% 45%, #166534 0%, #064e3b 45%, #022c22 100%)',
          }}
        >
          <svg viewBox="0 0 320 200" className="h-full w-full opacity-45">
            <path d="M0 140 Q80 90 160 125 T320 110 L320 200 L0 200 Z" fill="#065f46" />
            <circle cx="155" cy="95" r="44" fill="#15803d" opacity="0.6" />
            <text x="12" y="22" fill="#a7f3d0" fontSize="10" fontFamily="monospace">
              PRE · {preLabel}
            </text>
          </svg>
        </div>

        {/* AFTER layer (clipped by split slider) */}
        <div
          className="absolute inset-0"
          style={{
            clipPath: `inset(0 0 0 ${splitPct}%)`,
            background:
              'radial-gradient(circle at 35% 45%, #14532d 0%, #052e16 55%, #022c22 100%)',
          }}
        >
          <svg viewBox="0 0 320 200" className="h-full w-full">
            <path d="M0 140 Q80 90 160 125 T320 110 L320 200 L0 200 Z" fill="#064e3b" opacity="0.5" />
            {/* Disturbance clearing / scar patch */}
            <polygon
              points="125,75 185,68 205,112 162,134 118,118"
              fill={cause === 'fire' ? '#dc2626' : '#d97706'}
              opacity="0.72"
              stroke="#fef08a"
              strokeWidth="1.5"
              strokeDasharray="4 2"
            />
            <text x="145" y="22" fill="#fde68a" fontSize="10" fontFamily="monospace">
              POST · Alert #{alertId}
            </text>
          </svg>
        </div>

        {/* Divider handle */}
        <div
          className="pointer-events-none absolute top-0 bottom-0 w-0.5 bg-cyan-300 shadow-[0_0_8px_#22d3ee]"
          style={{ left: `${splitPct}%` }}
        />
      </div>

      <div className="flex items-center gap-3">
        <span className="font-mono text-[10px] text-emerald-300">BEFORE</span>
        <input
          type="range"
          min={0}
          max={100}
          value={splitPct}
          aria-label="Before and after imagery swipe"
          onChange={(e) => setSplitPct(Number(e.target.value))}
          className="h-1.5 flex-1 accent-cyan-400"
        />
        <span className="font-mono text-[10px] text-amber-300">AFTER</span>
      </div>
      <p className="font-mono text-[10px] text-slate-400">
        {preLabel} ↔ {postLabel} ({splitPct}%)
      </p>
    </div>
  );
}
