import { useEffect, useRef, useState } from 'react';
import { formatTimestamp } from '../utils/speakerUtils.js';

export default function WaveformTimeline({
  peaks = [],
  duration = 0,
  intervals = [],
  speakerMap = {},
  currentTime = 0,
  selectedIntervalId = null,
  onSeek,
  onCreateRange,
}) {
  const canvasRef = useRef(null);
  const [zoom, setZoom] = useState(1);
  const [dragStart, setDragStart] = useState(null);
  const [dragEnd, setDragEnd] = useState(null);

  const baseWidth = 900;
  const canvasWidth = Math.round(baseWidth * zoom);
  const canvasHeight = 160;
  const rulerHeight = 24;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;
    const waveH = h - rulerHeight;

    ctx.clearRect(0, 0, w, h);

    // Background
    ctx.fillStyle = '#020617';
    ctx.fillRect(0, 0, w, h);

    // Time ruler
    ctx.fillStyle = '#0f172a';
    ctx.fillRect(0, 0, w, rulerHeight);
    ctx.fillStyle = '#94a3b8';
    ctx.font = '10px monospace';
    if (duration > 0) {
      const tickCount = Math.max(4, Math.min(20, Math.floor(w / 90)));
      for (let i = 0; i <= tickCount; i += 1) {
        const t = (i / tickCount) * duration;
        const x = (i / tickCount) * w;
        ctx.fillRect(x, rulerHeight - 5, 1, 5);
        ctx.fillText(formatTimestamp(t), Math.min(x + 3, w - 42), 14);
      }
    }

    // Interval overlays
    if (duration > 0) {
      for (const iv of intervals) {
        const x1 = (iv.start / duration) * w;
        const x2 = (iv.end / duration) * w;
        const iw = Math.max(2, x2 - x1);
        const isSelected = iv.id === selectedIntervalId;

        if (iv.is_overlap) {
          ctx.fillStyle = isSelected ? 'rgba(244, 63, 94, 0.45)' : 'rgba(244, 63, 94, 0.25)';
        } else if (iv.confidence === 'low') {
          ctx.fillStyle = isSelected ? 'rgba(245, 158, 11, 0.45)' : 'rgba(245, 158, 11, 0.22)';
        } else {
          ctx.fillStyle = isSelected ? 'rgba(59, 130, 246, 0.45)' : 'rgba(59, 130, 246, 0.22)';
        }
        ctx.fillRect(x1, rulerHeight, iw, waveH);

        if (isSelected) {
          ctx.strokeStyle = '#ffffff';
          ctx.lineWidth = 1.5;
          ctx.strokeRect(x1, rulerHeight, iw, waveH);
        }
      }
    }

    // Waveform bars
    if (peaks.length > 0) {
      const barW = w / peaks.length;
      const midY = rulerHeight + waveH / 2;
      ctx.fillStyle = '#64748b';
      for (let i = 0; i < peaks.length; i += 1) {
        const amp = Math.max(0.02, peaks[i]) * (waveH * 0.45);
        ctx.fillRect(i * barW, midY - amp, Math.max(1, barW - 0.5), amp * 2);
      }
    }

    // Drag selection overlay
    if (duration > 0 && dragStart !== null && dragEnd !== null) {
      const s = Math.min(dragStart, dragEnd);
      const e = Math.max(dragStart, dragEnd);
      const x1 = (s / duration) * w;
      const x2 = (e / duration) * w;
      ctx.fillStyle = 'rgba(139, 92, 246, 0.35)';
      ctx.fillRect(x1, rulerHeight, Math.max(2, x2 - x1), waveH);
    }

    // Playback cursor
    if (duration > 0) {
      const cursorX = (currentTime / duration) * w;
      ctx.fillStyle = '#38bdf8';
      ctx.fillRect(cursorX, 0, 2, h);
    }
  }, [peaks, duration, intervals, speakerMap, currentTime, selectedIntervalId, canvasWidth, dragStart, dragEnd]);

  const timeFromEvent = (e) => {
    const rect = canvasRef.current.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    return ratio * duration;
  };

  const handleMouseDown = (e) => {
    if (!duration || !canvasRef.current) return;
    const t = timeFromEvent(e);
    setDragStart(t);
    setDragEnd(t);
  };

  const handleMouseMove = (e) => {
    if (dragStart === null || !duration || !canvasRef.current) return;
    setDragEnd(timeFromEvent(e));
  };

  const handleMouseUp = (e) => {
    if (dragStart === null || !duration || !canvasRef.current) return;
    const endT = timeFromEvent(e);
    const s = Math.min(dragStart, endT);
    const end = Math.max(dragStart, endT);
    setDragStart(null);
    setDragEnd(null);
    if (end - s >= 0.2 && onCreateRange) {
      onCreateRange(s, end);
    } else {
      onSeek(endT);
    }
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="text-sm font-semibold text-white">Waveform &amp; Speech Timeline</div>
        <div className="flex items-center gap-2 text-xs">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(1, +(z - 0.5).toFixed(1)))}
            className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-slate-700"
          >
            Zoom -
          </button>
          <span className="text-slate-400">{zoom}x</span>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(6, +(z + 0.5).toFixed(1)))}
            className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-slate-700"
          >
            Zoom +
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <canvas
          ref={canvasRef}
          width={canvasWidth}
          height={canvasHeight}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          className="block cursor-crosshair"
        />
      </div>

      <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-400">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-blue-500/60" /> High-confidence cut candidate
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-rose-500/60" /> Overlapping speech
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-amber-500/60" /> Uncertain (manual review)
        </span>
      </div>
    </div>
  );
}
