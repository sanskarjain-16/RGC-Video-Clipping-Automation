import { useState } from 'react';
import { Link } from 'react-router-dom';

function formatBytes(bytes) {
  if (!bytes) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

function formatDuration(seconds) {
  if (seconds == null) return 'Unknown';
  const mins = Math.floor(seconds / 60);
  const secs = Math.round(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, '0')}`;
}

export default function FileCard({ file, job, analysis, onExtract, onAnalyze, onDelete }) {
  const [showDetails, setShowDetails] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const isAnalysisJob = job?.job_type === 'analysis';
  const status = !isAnalysisJob && job?.status ? job.status : file.audio_extraction_status;
  const progress = !isAnalysisJob && job?.progress != null
    ? job.progress
    : status === 'completed' || status === 'ready'
      ? 100
      : 0;
  const audioReady = file.audio_extraction_status === 'ready' || file.audio_extraction_status === 'completed';

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 shadow-lg">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="truncate text-base font-semibold text-white">
              {file.original_filename}
            </h3>
            <span
              className={`rounded-md px-2 py-0.5 text-xs font-medium uppercase ${
                file.media_type === 'video'
                  ? 'bg-violet-500/15 text-violet-300 border border-violet-500/30'
                  : 'bg-blue-500/15 text-blue-300 border border-blue-500/30'
              }`}
            >
              {file.media_type}
            </span>
          </div>

          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
            <span>Size: {formatBytes(file.file_size)}</span>
            <span>Duration: {formatDuration(file.duration)}</span>
            <span>Format: {file.format}</span>
            {file.resolution && <span>Resolution: {file.resolution}</span>}
            <span>Upload: {file.upload_status}</span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowDetails((v) => !v)}
            className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
          >
            {showDetails ? 'Hide Details' : 'View Details'}
          </button>

          {(status === 'pending' || status === 'failed') && file.media_type === 'video' && (
            <button
              type="button"
              onClick={() => onExtract(file.file_id)}
              className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-500"
            >
              {status === 'failed' ? 'Retry Extraction' : 'Extract Audio'}
            </button>
          )}

          {audioReady && (
            <button
              type="button"
              disabled={isAnalysisJob && (job?.status === 'pending' || job?.status === 'processing')}
              onClick={() => onAnalyze(file.file_id)}
              className="rounded-lg bg-violet-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-violet-500 disabled:opacity-50"
            >
              {isAnalysisJob && (job?.status === 'pending' || job?.status === 'processing')
                ? 'Analyzing...'
                : 'Analyze Audio'}
            </button>
          )}

          {!confirmDelete ? (
            <button
              type="button"
              onClick={() => setConfirmDelete(true)}
              className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
            >
              Delete
            </button>
          ) : (
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => onDelete(file.file_id)}
                className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-500"
              >
                Confirm Delete
              </button>
              <button
                type="button"
                onClick={() => setConfirmDelete(false)}
                className="rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Extraction Status */}
      <div className="mt-4 rounded-xl border border-slate-800 bg-slate-950/60 p-3">
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-300">
            Audio Status:{' '}
            <strong className="capitalize text-white">{status}</strong>
            {job?.current_step ? ` — ${job.current_step}` : ''}
          </span>
          <span className="text-slate-400">{progress}%</span>
        </div>
        {(status === 'processing' || status === 'pending') && (
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className="h-full bg-gradient-to-r from-blue-500 to-violet-500 transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
        )}
        {job?.error && (
          <p className="mt-2 text-xs text-rose-400">{job.error}</p>
        )}
      </div>

      {isAnalysisJob && (job?.status === 'pending' || job?.status === 'processing') && (
        <div className="mt-3 rounded-xl border border-violet-500/30 bg-violet-500/10 p-3 text-xs text-violet-200">
          AI Analysis: {job.current_step} ({job.progress}%)
        </div>
      )}

      {analysis && (
        <div className="mt-3 rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="font-medium text-white">AI Analysis Summary</div>
            <Link
              to={`/files/${file.file_id}/analysis`}
              className="rounded-lg bg-blue-600 px-3 py-1 text-xs font-medium text-white hover:bg-blue-500"
            >
              Open Workspace
            </Link>
          </div>
          <div className="mt-2 grid grid-cols-2 gap-2 text-slate-300 sm:grid-cols-4">
            <div>Speakers: <span className="font-semibold text-white">{analysis.speaker_count}</span></div>
            <div>
              Dominant:{' '}
              <span className="font-semibold text-white">
                {analysis.dominant_speaker?.speaker_id || 'Uncertain'}
                {analysis.dominant_speaker?.is_uncertain ? ' (Uncertain)' : ''}
              </span>
            </div>
            <div>Background Intervals: <span className="font-semibold text-white">{analysis.background_count}</span></div>
            <div>Overlaps: <span className="font-semibold text-white">{analysis.overlap_count}</span></div>
          </div>
        </div>
      )}

      {showDetails && (
        <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl border border-slate-800 bg-slate-950/40 p-3 text-xs text-slate-400 sm:grid-cols-3">
          <div>Project ID: <span className="text-slate-200">{file.file_id}</span></div>
          <div>Audio Codec: <span className="text-slate-200">{file.audio_codec || 'N/A'}</span></div>
          <div>Video Codec: <span className="text-slate-200">{file.video_codec || 'N/A'}</span></div>
          <div>Frame Rate: <span className="text-slate-200">{file.frame_rate ? `${file.frame_rate} fps` : 'N/A'}</span></div>
        </div>
      )}
    </div>
  );
}
