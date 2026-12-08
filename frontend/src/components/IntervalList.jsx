import { formatTimestamp } from '../utils/speakerUtils.js';

const STATUS_BADGE = {
  pending_review: 'bg-slate-800 text-slate-300',
  approved_for_removal: 'bg-rose-500/20 text-rose-300 border border-rose-500/30',
  rejected_keep: 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30',
};

export default function IntervalList({
  intervals = [],
  decisions = {},
  speakerMap = {},
  selectedId = null,
  selectedIds = [],
  onToggleSelect,
  onSelect,
  onApprove,
  onReject,
  onRestore,
  onDelete,
}) {
  if (intervals.length === 0) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 text-center text-sm text-slate-400">
        No background or overlapping speech intervals detected.
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <h3 className="mb-3 text-sm font-semibold text-white">
        Detected Intervals ({intervals.length})
      </h3>
      <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
        {intervals.map((iv) => {
          const spk = speakerMap[iv.speaker_id] || {
            label: iv.speaker_id,
            color: '#94a3b8',
          };
          const selected = iv.id === selectedId;
          const checked = selectedIds.includes(iv.id);
          const reviewStatus = decisions[iv.id] || 'pending_review';
          const isDominant = iv.classification === 'dominant';

          return (
            <div
              key={iv.id}
              onClick={() => onSelect(iv)}
              className={`flex cursor-pointer flex-wrap items-center justify-between gap-3 rounded-xl border p-3 text-xs transition ${
                selected
                  ? 'border-blue-500 bg-blue-500/10'
                  : 'border-slate-800 bg-slate-950/60 hover:border-slate-700'
              }`}
            >
              <div className="flex items-center gap-2.5">
                <input
                  type="checkbox"
                  checked={checked}
                  disabled={isDominant}
                  onClick={(e) => e.stopPropagation()}
                  onChange={() => onToggleSelect(iv.id)}
                  className="h-3.5 w-3.5 accent-blue-500"
                />
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: spk.color }}
                />
                <span className="font-mono text-white">
                  {formatTimestamp(iv.start)} – {formatTimestamp(iv.end)}
                </span>
                <span className="text-slate-400">
                  ({(iv.end - iv.start).toFixed(2)}s)
                </span>
                <span className="text-slate-300">{spk.label}</span>
                {iv.is_overlap && (
                  <span className="rounded-md bg-rose-500/15 px-2 py-0.5 font-medium text-rose-300">
                    Overlap
                  </span>
                )}
                <span className="rounded-md bg-slate-800 px-2 py-0.5 capitalize text-slate-200">
                  {iv.confidence}
                </span>
                <span
                  className={`rounded-md px-2 py-0.5 ${STATUS_BADGE[reviewStatus] || STATUS_BADGE.pending_review}`}
                >
                  {reviewStatus.replaceAll('_', ' ')}
                </span>
              </div>

              <div
                className="flex flex-wrap items-center gap-1.5"
                onClick={(e) => e.stopPropagation()}
              >
                {!isDominant && (
                  <button
                    type="button"
                    onClick={() => onApprove(iv)}
                    className="rounded-md bg-rose-600/80 px-2.5 py-1 font-medium text-white hover:bg-rose-500"
                  >
                    Approve Cut
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => onReject(iv)}
                  className="rounded-md bg-emerald-600/80 px-2.5 py-1 font-medium text-white hover:bg-emerald-500"
                >
                  Keep
                </button>
                {reviewStatus !== 'pending_review' && (
                  <button
                    type="button"
                    onClick={() => onRestore(iv)}
                    className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-slate-700"
                  >
                    Restore
                  </button>
                )}
                {onDelete && (
                  <button
                    type="button"
                    onClick={() => onDelete(iv)}
                    className="rounded-md border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-rose-300 hover:bg-rose-500/20"
                  >
                    Delete
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
