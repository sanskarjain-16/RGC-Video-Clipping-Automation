import { useState } from 'react';
import { formatTimestamp } from '../utils/speakerUtils.js';

export default function CutPlanPreview({
  cutPlan,
  exportJob,
  exportDownloadUrl,
  onGenerate,
  onClear,
  onExport,
  onSelectRange,
}) {
  const [selectedRange, setSelectedRange] = useState(null);

  const handleRangeClick = (range) => {
    setSelectedRange(range);
    if (onSelectRange) onSelectRange(range);
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <h3 className="text-sm font-semibold text-white">Cut Plan Preview</h3>
          {cutPlan?.is_stale && (
            <span className="rounded-full border border-amber-500/30 bg-amber-500/15 px-2.5 py-0.5 text-xs font-medium text-amber-300">
              Stale — Regenerate Required
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 text-xs">
          <button
            type="button"
            onClick={onGenerate}
            className="rounded-lg bg-blue-600 px-3.5 py-1.5 font-medium text-white hover:bg-blue-500"
          >
            {cutPlan ? 'Regenerate Plan' : 'Generate Cut Plan'}
          </button>
          {cutPlan && !cutPlan.is_stale && cutPlan.validation_status === 'valid' && (
            <button
              type="button"
              disabled={exportJob?.status === 'pending' || exportJob?.status === 'processing'}
              onClick={onExport}
              className="rounded-lg bg-emerald-600 px-3.5 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              {exportJob?.status === 'pending' || exportJob?.status === 'processing'
                ? `Exporting (${exportJob.progress}%)...`
                : 'Export Cleaned Media'}
            </button>
          )}
          {cutPlan && (
            <button
              type="button"
              onClick={() => {
                setSelectedRange(null);
                onClear();
              }}
              className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-slate-200 hover:bg-slate-700"
            >
              Clear Plan
            </button>
          )}
        </div>
      </div>

      {!cutPlan ? (
        <p className="mt-3 text-xs text-slate-400">
          Generate a cut plan to preview which sections of the recording will be retained or removed based on your approved decisions.
        </p>
      ) : (
        <div className="mt-4 space-y-4">
          {/* Summary metrics */}
          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <div className="text-slate-400">Original Duration</div>
              <div className="mt-1 font-mono text-sm font-semibold text-white">
                {cutPlan.total_original_duration.toFixed(2)}s
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <div className="text-slate-400">Proposed Removal</div>
              <div className="mt-1 font-mono text-sm font-semibold text-rose-400">
                -{cutPlan.total_removal_duration.toFixed(2)}s
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <div className="text-slate-400">Expected Final</div>
              <div className="mt-1 font-mono text-sm font-semibold text-emerald-400">
                {cutPlan.total_retained_duration.toFixed(2)}s
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <div className="text-slate-400">Approved Intervals</div>
              <div className="mt-1 font-mono text-sm font-semibold text-white">
                {cutPlan.approved_interval_ids.length}
              </div>
            </div>
          </div>

          {/* Visual retained vs removal bar */}
          {cutPlan.source_duration > 0 && (
            <div className="relative h-7 w-full overflow-hidden rounded-lg border border-slate-800 bg-emerald-500/20">
              {cutPlan.removal_ranges.map((rem, idx) => {
                const left = (rem.start / cutPlan.source_duration) * 100;
                const width = Math.max(0.5, (rem.duration / cutPlan.source_duration) * 100);
                return (
                  <button
                    key={idx}
                    type="button"
                    title={`Remove ${formatTimestamp(rem.start)} - ${formatTimestamp(rem.end)}`}
                    onClick={() => handleRangeClick(rem)}
                    className="absolute top-0 h-full bg-rose-500/70 hover:bg-rose-400"
                    style={{ left: `${left}%`, width: `${width}%` }}
                  />
                );
              })}
            </div>
          )}

          {cutPlan.warnings.length > 0 && (
            <div className="space-y-1 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-300">
              {cutPlan.warnings.map((w, i) => (
                <div key={i}>{w}</div>
              ))}
            </div>
          )}

          {selectedRange && (
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-300">
              Selected Removal Range:{' '}
              <span className="font-mono text-white">
                {formatTimestamp(selectedRange.start)} – {formatTimestamp(selectedRange.end)}
              </span>{' '}
              ({selectedRange.duration.toFixed(2)}s) &bull; Source IDs:{' '}
              <span className="font-mono text-slate-200">
                {selectedRange.source_interval_ids.join(', ')}
              </span>
            </div>
          )}

          {exportJob && (
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-slate-300">
                  Export Status: <strong className="capitalize text-white">{exportJob.status}</strong> — {exportJob.current_step}
                </span>
                {exportJob.status === 'completed' && exportDownloadUrl && (
                  <a
                    href={exportDownloadUrl}
                    download={exportJob.output_filename}
                    className="rounded-lg bg-emerald-600 px-3 py-1 font-medium text-white hover:bg-emerald-500"
                  >
                    Download {exportJob.output_filename}
                  </a>
                )}
              </div>
              {exportJob.error && <p className="mt-1 text-rose-400">{exportJob.error}</p>}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
