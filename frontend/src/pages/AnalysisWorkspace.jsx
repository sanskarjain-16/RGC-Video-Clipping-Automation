import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import AudioPlayer from '../components/AudioPlayer.jsx';
import ComparisonPlayer from '../components/ComparisonPlayer.jsx';
import CutPlanPreview from '../components/CutPlanPreview.jsx';
import IntervalDetails from '../components/IntervalDetails.jsx';
import IntervalList from '../components/IntervalList.jsx';
import SpeakerLegend from '../components/SpeakerLegend.jsx';
import SpeakerPanel from '../components/SpeakerPanel.jsx';
import WaveformTimeline from '../components/WaveformTimeline.jsx';
import {
  bulkUpdateReviews,
  createManualInterval,
  deleteCutPlan,
  deleteReviewInterval,
  generateCutPlan,
  getAnalysis,
  getAudioUrl,
  getCutPlan,
  getExportDownloadUrl,
  getExportJob,
  getFile,
  getLatestExport,
  getOriginalMediaUrl,
  getReviews,
  getWaveform,
  mergeIntervals,
  redoReview,
  restoreReview,
  splitInterval,
  startExport,
  undoReview,
  updateIntervalBounds,
  updateReview,
} from '../services/api.js';
import { buildSpeakerMap } from '../utils/speakerUtils.js';

export default function AnalysisWorkspace() {
  const { fileId } = useParams();
  const audioRef = useRef(null);

  const [file, setFile] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [waveform, setWaveform] = useState(null);
  const [reviewState, setReviewState] = useState({ decisions: {}, can_undo: false, can_redo: false });
  const [cutPlan, setCutPlan] = useState(null);
  const [exportJob, setExportJob] = useState(null);
  const [selectedIds, setSelectedIds] = useState([]);
  const [filterMode, setFilterMode] = useState('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [warnings, setWarnings] = useState([]);
  const [currentTime, setCurrentTime] = useState(0);
  const [selectedInterval, setSelectedInterval] = useState(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    setWarnings([]);

    Promise.all([getFile(fileId), getAnalysis(fileId)])
      .then(([f, a]) => {
        if (!active) return;
        setFile(f);
        setAnalysis({
          ...a,
          speakers: Array.isArray(a?.speakers) ? a.speakers : [],
          intervals: Array.isArray(a?.intervals) ? a.intervals : [],
        });

        getWaveform(fileId, 800)
          .then((w) => active && setWaveform(w))
          .catch((err) =>
            active && setWarnings((prev) => [...prev, `Waveform unavailable: ${err.message}`])
          );

        getReviews(fileId)
          .then((r) => active && setReviewState(r))
          .catch((err) =>
            active && setWarnings((prev) => [...prev, `Reviews unavailable: ${err.message}`])
          );

        getCutPlan(fileId).then((p) => active && setCutPlan(p)).catch(() => active && setCutPlan(null));
        getLatestExport(fileId).then((e) => active && setExportJob(e)).catch(() => active && setExportJob(null));
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [fileId]);

  const speakerMap = useMemo(
    () =>
      buildSpeakerMap(
        analysis?.speakers || [],
        analysis?.dominant_speaker?.speaker_id
      ),
    [analysis]
  );

  const handleSeek = (timeSec) => {
    if (audioRef.current) {
      audioRef.current.currentTime = timeSec;
      setCurrentTime(timeSec);
    }
  };

  const effectiveIntervals = useMemo(() => {
    if (!analysis) return [];
    const edited = reviewState.edited_intervals || {};
    const deleted = new Set(reviewState.deleted_intervals || []);
    const base = analysis.intervals
      .filter((iv) => !deleted.has(iv.id))
      .map((iv) => (edited[iv.id] ? { ...iv, ...edited[iv.id] } : iv));
    const manuals = (reviewState.manual_intervals || []).filter(
      (m) => !deleted.has(m.id)
    );
    const all = [...base, ...manuals];
    all.sort((a, b) => a.start - b.start);
    return all;
  }, [analysis, reviewState]);

  const filteredIntervals = useMemo(() => {
    if (!analysis) return [];
    const dur = analysis.duration || 0;
    return effectiveIntervals.filter((iv) => {
      if (filterMode === 'beginning') return iv.start <= 30;
      if (filterMode === 'ending') return iv.end >= Math.max(0, dur - 30);
      if (filterMode === 'short') return iv.end - iv.start < 1.5;
      if (filterMode === 'overlap') return iv.is_overlap;
      if (filterMode === 'uncertain') return iv.confidence === 'low';
      return true;
    });
  }, [effectiveIntervals, filterMode, analysis]);

  const handleCreateRange = async (start, end) => {
    try {
      const next = await createManualInterval(fileId, start, end, 'manual_selection');
      setReviewState(next);
      if (cutPlan) setCutPlan((p) => (p ? { ...p, is_stale: true } : null));
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSelectInterval = (iv) => {
    setSelectedInterval(iv);
    handleSeek(iv.start);
  };

  const handleApprove = async (iv) => {
    let ack = false;
    if (iv.is_overlap) {
      ack = window.confirm(
        'Approving this interval may remove speech from both the main and background speakers. Continue?'
      );
      if (!ack) return;
    }
    try {
      const next = await updateReview(fileId, iv.id, 'approved_for_removal', ack);
      setReviewState(next);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReject = async (iv) => {
    try {
      const next = await updateReview(fileId, iv.id, 'rejected_keep', false);
      setReviewState(next);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRestore = async (iv) => {
    try {
      const next = await restoreReview(fileId, iv.id);
      setReviewState(next);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleUndo = async () => {
    try {
      const next = await undoReview(fileId);
      setReviewState(next);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRedo = async () => {
    try {
      const next = await redoReview(fileId);
      setReviewState(next);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleToggleSelect = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleSelectEligible = () => {
    if (!analysis) return;
    const eligible = analysis.intervals
      .filter((iv) => iv.classification !== 'dominant' && iv.confidence !== 'low')
      .map((iv) => iv.id);
    setSelectedIds(eligible);
  };

  const handleBulk = async (status) => {
    if (selectedIds.length === 0) return;
    let ack = false;
    if (status === 'approved_for_removal') {
      const hasOverlap = analysis?.intervals.some(
        (iv) => selectedIds.includes(iv.id) && iv.is_overlap
      );
      if (hasOverlap) {
        ack = window.confirm(
          'Selection includes overlapping speech. Approving may remove speech from both the main and background speakers. Continue?'
        );
        if (!ack) return;
      }
    }
    try {
      const next = await bulkUpdateReviews(fileId, selectedIds, status, ack);
      setReviewState(next);
      setSelectedIds([]);
      if (cutPlan) setCutPlan((p) => (p ? { ...p, is_stale: true } : null));
    } catch (err) {
      setError(err.message);
    }
  };

  const handleGenerateCutPlan = async () => {
    try {
      const plan = await generateCutPlan(fileId);
      setCutPlan(plan);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleClearCutPlan = async () => {
    try {
      await deleteCutPlan(fileId);
      setCutPlan(null);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleStartExport = async () => {
    setError('');
    try {
      const job = await startExport(fileId);
      setExportJob(job);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    if (!exportJob || (exportJob.status !== 'pending' && exportJob.status !== 'processing')) {
      return;
    }
    const timer = setInterval(async () => {
      try {
        const updated = await getExportJob(fileId, exportJob.job_id);
        setExportJob(updated);
      } catch {
        // ignore transient poll errors
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [exportJob, fileId]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-6xl space-y-6 px-6 py-6">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <div>
            <Link
              to="/"
              className="text-xs font-medium text-blue-400 hover:text-blue-300"
            >
              &larr; Back to Dashboard
            </Link>
            <h1 className="mt-1 text-xl font-semibold text-white">
              {file ? file.original_filename : 'Analysis Workspace'}
            </h1>
            {file && (
              <p className="mt-1 text-xs text-slate-400">
                {file.media_type.toUpperCase()} &bull; {file.format}
                {file.resolution ? ` • ${file.resolution}` : ''}
                {analysis ? ` • ${analysis.duration.toFixed(2)}s` : ''}
              </p>
            )}
          </div>
        </div>

        {loading && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
            Loading analysis workspace...
          </div>
        )}

        {error && (
          <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
            {error}
          </div>
        )}

        {warnings.length > 0 && (
          <div className="space-y-1 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-300">
            {warnings.map((w, i) => (
              <div key={i}>{w}</div>
            ))}
          </div>
        )}

        {!loading && analysis && (
          <>
            <audio
              ref={audioRef}
              src={getAudioUrl(fileId)}
              onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
            />

            <AudioPlayer
              audioRef={audioRef}
              duration={analysis.duration}
              currentTime={currentTime}
              onSeek={handleSeek}
            />

            <WaveformTimeline
              peaks={waveform?.peaks || []}
              duration={analysis.duration}
              intervals={effectiveIntervals}
              speakerMap={speakerMap}
              currentTime={currentTime}
              selectedIntervalId={selectedInterval?.id}
              onSeek={handleSeek}
              onCreateRange={handleCreateRange}
            />

            <div className="grid gap-6 lg:grid-cols-3">
              <div className="space-y-4 lg:col-span-2">
                <div className="flex flex-wrap gap-2 text-xs">
                  {[
                    ['all', 'All'],
                    ['beginning', 'First 30s'],
                    ['ending', 'Last 30s'],
                    ['short', 'Short (<1.5s)'],
                    ['overlap', 'Overlaps'],
                    ['uncertain', 'Uncertain'],
                  ].map(([key, label]) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setFilterMode(key)}
                      className={`rounded-full px-3 py-1 font-medium ${
                        filterMode === key
                          ? 'bg-blue-600 text-white'
                          : 'border border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                <IntervalList
                  intervals={filteredIntervals}
                  decisions={reviewState.decisions}
                  speakerMap={speakerMap}
                  selectedId={selectedInterval?.id}
                  selectedIds={selectedIds}
                  onToggleSelect={handleToggleSelect}
                  onSelect={(iv) => {
                    setSelectedInterval(iv);
                    handleSeek(iv.start);
                  }}
                  onApprove={handleApprove}
                  onReject={handleReject}
                  onRestore={handleRestore}
                  onDelete={async (iv) => {
                    try {
                      const next = await deleteReviewInterval(fileId, iv.id);
                      setReviewState(next);
                      if (selectedInterval?.id === iv.id) setSelectedInterval(null);
                      if (cutPlan) setCutPlan((p) => (p ? { ...p, is_stale: true } : null));
                    } catch (err) {
                      setError(err.message);
                    }
                  }}
                />
              </div>

              <SpeakerPanel
                speakers={analysis.speakers}
                intervals={effectiveIntervals}
                decisions={reviewState.decisions}
                speakerMap={speakerMap}
                dominantSpeaker={analysis.dominant_speaker}
                onSelectInterval={(iv) => {
                  setSelectedInterval(iv);
                  handleSeek(iv.start);
                }}
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleSelectEligible}
                  className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-slate-200 hover:bg-slate-700"
                >
                  Select Eligible
                </button>
                <button
                  type="button"
                  disabled={selectedIds.length === 0}
                  onClick={() => handleBulk('approved_for_removal')}
                  className="rounded-lg bg-rose-600 px-3 py-1.5 font-medium text-white hover:bg-rose-500 disabled:opacity-40"
                >
                  Approve Selected ({selectedIds.length})
                </button>
                <button
                  type="button"
                  disabled={selectedIds.length === 0}
                  onClick={() => handleBulk('rejected_keep')}
                  className="rounded-lg bg-emerald-600 px-3 py-1.5 font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
                >
                  Keep Selected
                </button>
                {selectedIds.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setSelectedIds([])}
                    className="rounded-lg border border-slate-700 px-2.5 py-1.5 text-slate-300 hover:bg-slate-800"
                  >
                    Clear
                  </button>
                )}
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={!reviewState.can_undo}
                  onClick={handleUndo}
                  className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-slate-200 hover:bg-slate-700 disabled:opacity-40"
                >
                  Undo
                </button>
                <button
                  type="button"
                  disabled={!reviewState.can_redo}
                  onClick={handleRedo}
                  className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-slate-200 hover:bg-slate-700 disabled:opacity-40"
                >
                  Redo
                </button>
              </div>
            </div>

            <IntervalList
              intervals={analysis.intervals}
              decisions={reviewState.decisions}
              speakerMap={speakerMap}
              selectedId={selectedInterval?.id}
              selectedIds={selectedIds}
              onToggleSelect={handleToggleSelect}
              onSelect={handleSelectInterval}
              onApprove={handleApprove}
              onReject={handleReject}
              onRestore={handleRestore}
            />

            <IntervalDetails
              interval={selectedInterval}
              speakerMap={speakerMap}
              onUpdateBounds={async (id, s, e) => {
                try {
                  const next = await updateIntervalBounds(fileId, id, s, e);
                  setReviewState(next);
                  if (cutPlan) setCutPlan((p) => (p ? { ...p, is_stale: true } : null));
                } catch (err) {
                  setError(err.message);
                }
              }}
              onSplit={async (id, mid) => {
                try {
                  const next = await splitInterval(fileId, id, mid);
                  setReviewState(next);
                  if (cutPlan) setCutPlan((p) => (p ? { ...p, is_stale: true } : null));
                } catch (err) {
                  setError(err.message);
                }
              }}
            />

            <CutPlanPreview
              cutPlan={cutPlan}
              exportJob={exportJob}
              exportDownloadUrl={
                exportJob?.status === 'completed'
                  ? getExportDownloadUrl(fileId, exportJob.job_id)
                  : null
              }
              onGenerate={handleGenerateCutPlan}
              onClear={handleClearCutPlan}
              onExport={handleStartExport}
              onSelectRange={(r) => handleSeek(r.start)}
            />

            {exportJob?.status === 'completed' && (
              <ComparisonPlayer
                mediaType={file?.media_type}
                originalUrl={getOriginalMediaUrl(fileId)}
                cleanedUrl={getExportDownloadUrl(fileId, exportJob.job_id)}
                originalDuration={analysis.duration}
                cleanedDuration={exportJob.output_duration}
              />
            )}
          </>
        )}
      </div>
    </div>
  );
}
