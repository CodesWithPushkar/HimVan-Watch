'use client';

import { ChevronDown, ChevronUp, Pause, Play } from 'lucide-react';
import { useHimVanStore } from '@/lib/store';

export default function TimeScrubber() {
  const {
    scrubberCollapsed,
    setScrubberCollapsed,
    timelineIndex,
    setTimelineIndex,
    timelinePlaying,
    setTimelinePlaying,
    timelineSpeed,
    setTimelineSpeed,
  } = useHimVanStore();

  const offsetHours = Math.round((100 - timelineIndex) * 0.72);
  const label = timelineIndex >= 99 ? 'NOW' : `-${offsetHours}h`;

  return (
    <div className="fixed bottom-[72px] left-1/2 z-30 -translate-x-1/2 md:bottom-3.5">
      {scrubberCollapsed ? (
        <button
          type="button"
          onClick={() => setScrubberCollapsed(false)}
          title="Expand timeline scrubber"
          aria-label="Expand timeline scrubber"
          className="group flex flex-col items-center gap-1 rounded-full px-4 py-1.5 transition hover:bg-[#07130e]/70"
        >
          <span className="flex items-center gap-1.5 font-mono text-[10px] text-emerald-200/70 opacity-0 transition group-hover:opacity-100">
            <ChevronUp className="h-3 w-3" /> {label} · {timelineSpeed}x
          </span>
          <span className="block h-1.5 w-44 rounded-full bg-emerald-400/55 shadow-[0_0_12px_rgba(52,211,153,0.45)] transition-all group-hover:w-52 group-hover:bg-emerald-300" />
        </button>
      ) : (
        <div className="flex items-center gap-2 rounded-full border border-emerald-400/20 bg-[#07130e]/82 px-3 py-1.5 shadow-[0_8px_32px_rgba(0,0,0,0.55)] backdrop-blur-xl">
          <button
            type="button"
            onClick={() => setTimelinePlaying(!timelinePlaying)}
            aria-label={timelinePlaying ? 'Pause playback' : 'Play timeline'}
            className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-400/20 text-emerald-200 transition hover:bg-emerald-400 hover:text-black"
          >
            {timelinePlaying ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3 translate-x-[0.5px]" />}
          </button>

          <input
            type="range"
            min={0}
            max={100}
            value={timelineIndex}
            onChange={(e) => setTimelineIndex(Number(e.target.value))}
            aria-label="Timeline position"
            className="h-1 w-28 accent-emerald-400 sm:w-44"
          />

          <div className="flex items-center rounded-full border border-emerald-400/15 bg-[#0b1d15]/80 p-0.5 font-mono text-[10px]">
            {([1, 2, 4] as const).map((spd) => (
              <button
                key={spd}
                type="button"
                onClick={() => setTimelineSpeed(spd)}
                className={`rounded-full px-1.5 py-0.5 transition ${
                  timelineSpeed === spd ? 'bg-emerald-400 font-bold text-black' : 'text-emerald-200/70 hover:text-white'
                }`}
              >
                {spd}x
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => {
              setTimelinePlaying(false);
              setTimelineIndex(100);
            }}
            className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-semibold transition ${
              timelineIndex >= 99
                ? 'bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-400/35'
                : 'text-emerald-200/70 hover:text-white'
            }`}
          >
            NOW
          </button>

          <button
            type="button"
            onClick={() => setScrubberCollapsed(true)}
            title="Collapse scrubber to thin line"
            aria-label="Collapse timeline scrubber"
            className="rounded-full p-1 text-emerald-200/55 hover:bg-emerald-500/15 hover:text-emerald-100"
          >
            <ChevronDown className="h-3.5 w-3.5" />
          </button>
        </div>
      )}
    </div>
  );
}
