import { useEffect, useState } from 'react';
import { formatTimestamp } from '../utils/speakerUtils.js';

export default function IntervalDetails({
  interval,
  speakerMap = {},
  onUpdateBounds,
  onSplit,
}) {
  const [startVal, setStartVal] = useState('');
  const [endVal, setEndVal] = useState('');

  useEffect(() => {
    if (interval) {
      setStartVal(String(interval.start));
      setEndVal(String(interval.end));
    }
  }, [interval]);

  if (!interval) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 text-xs text-slate-400">
        Select an interval above (or drag across the waveform) to inspect or edit its boundaries.
      </div>
    );
  }

  const spk = speakerMap[interval.speaker_id] || { label: interval.speaker_id };

  const handleSaveBounds = (e) => {
    e.preventDefault();
    if (onUpdateBounds) {
      onUpdateBounds(interval.id, parseFloat(startVal), parseFloat(endVal));
    }
  };

  const handleSplitMid = () => {
    if (onSplit) {
      const mid = (interval.start + interval.end) / 2;
      onSplit(interval.id, mid);
    }
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 text-xs space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-white">Interval Details &amp; Editing</h3>
        {onSplit && (
          <button
            type="button"
            onClick={handleSplitMid}
            className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1 text-slate-200 hover:bg-slate-700"
          >
            Split at Midpoint
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 text-slate-300 sm:grid-cols-4">
        <div>Start: <span className="font-mono text-white">{formatTimestamp(interval.start)}</span></div>
        <div>End: <span className="font-mono text-white">{formatTimestamp(interval.end)}</span></div>
        <div>Duration: <span className="text-white">{(interval.end - interval.start).toFixed(3)}s</span></div>
        <div>Speaker: <span className="text-white">{spk.label}</span></div>
      </div>

      {onUpdateBounds && (
        <form onSubmit={handleSaveBounds} className="flex flex-wrap items-end gap-3 border-t border-slate-800 pt-3">
          <label className="flex flex-col gap-1 text-slate-400">
            Start (s)
            <input
              type="number"
              step="0.01"
              value={startVal}
              onChange={(e) => setStartVal(e.target.value)}
              className="w-24 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-white"
            />
          </label>
          <label className="flex flex-col gap-1 text-slate-400">
            End (s)
            <input
              type="number"
              step="0.01"
              value={endVal}
              onChange={(e) => setEndVal(e.target.value)}
              className="w-24 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-white"
            />
          </label>
          <button
            type="submit"
            className="rounded-lg bg-blue-600 px-3 py-1.5 font-medium text-white hover:bg-blue-500"
          >
            Update Bounds
          </button>
        </form>
      )}
    </div>
  );
}
