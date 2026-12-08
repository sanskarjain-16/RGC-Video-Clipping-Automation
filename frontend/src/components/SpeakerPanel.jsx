import { useState } from 'react';
import { formatTimestamp } from '../utils/speakerUtils.js';

export default function SpeakerPanel({
  speakers = [],
  intervals = [],
  decisions = {},
  speakerMap = {},
  dominantSpeaker,
  onSelectInterval,
}) {
  const [expanded, setExpanded] = useState({});

  const toggle = (id) =>
    setExpanded((prev) => ({ ...prev, [id]: !prev[id] }));

  return (
    <aside className="rounded-2xl border border-slate-800 bg-slate-900/80 p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-white">Speakers &amp; Intervals</h3>
        {dominantSpeaker?.is_uncertain && (
          <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[11px] text-amber-300">
            Uncertain
          </span>
        )}
      </div>

      <div className="space-y-2">
        {speakers.map((spk, idx) => {
          const info = speakerMap[spk.speaker_id] || {
            label: `Speaker ${idx + 1}`,
            color: '#94a3b8',
          };
          const spkIntervals = intervals.filter((iv) => iv.speaker_id === spk.speaker_id);
          const isOpen = !!expanded[spk.speaker_id];

          return (
            <div
              key={spk.speaker_id}
              className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs"
            >
              <button
                type="button"
                onClick={() => toggle(spk.speaker_id)}
                className="flex w-full items-center justify-between text-left"
              >
                <div className="flex items-center gap-2">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: info.color }}
                  />
                  <span className="font-medium text-white">{info.label}</span>
                  <span className="text-slate-400">
                    ({spk.total_duration.toFixed(1)}s &bull; {spkIntervals.length})
                  </span>
                </div>
                <span className="text-slate-400">{isOpen ? '−' : '+'}</span>
              </button>

              {isOpen && (
                <div className="mt-2 max-h-48 space-y-1 overflow-y-auto border-t border-slate-800 pt-2">
                  {spkIntervals.length === 0 ? (
                    <div className="text-slate-500">No intervals</div>
                  ) : (
                    spkIntervals.map((iv) => (
                      <button
                        key={iv.id}
                        type="button"
                        onClick={() => onSelectInterval(iv)}
                        className="flex w-full items-center justify-between rounded-lg px-2 py-1 text-left hover:bg-slate-800/80"
                      >
                        <span className="font-mono text-slate-200">
                          {formatTimestamp(iv.start)} – {formatTimestamp(iv.end)}
                        </span>
                        <span className="capitalize text-slate-400">
                          {(decisions[iv.id] || 'pending_review').replaceAll('_', ' ')}
                        </span>
                      </button>
                    ))
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </aside>
  );
}
