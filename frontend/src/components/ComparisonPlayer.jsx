import { useState } from 'react';

export default function ComparisonPlayer({
  mediaType,
  originalUrl,
  cleanedUrl,
  originalDuration,
  cleanedDuration,
}) {
  const [activeSide, setActiveSide] = useState(null);

  const isVideo = mediaType === 'video';

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-white">
          Original vs. Cleaned Comparison
        </h3>
        {activeSide && (
          <span className="rounded-full border border-blue-500/30 bg-blue-500/10 px-2.5 py-0.5 text-xs font-medium text-blue-300">
            Playing: {activeSide === 'original' ? 'Original' : 'Cleaned'}
          </span>
        )}
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
          <div className="mb-2 flex items-center justify-between text-xs">
            <span className="font-medium text-slate-200">Original Media</span>
            <span className="font-mono text-slate-400">
              {originalDuration?.toFixed(2)}s
            </span>
          </div>
          {isVideo ? (
            <video
              controls
              src={originalUrl}
              onPlay={() => setActiveSide('original')}
              className="w-full rounded-lg bg-black"
            />
          ) : (
            <audio
              controls
              src={originalUrl}
              onPlay={() => setActiveSide('original')}
              className="w-full"
            />
          )}
        </div>

        <div className="rounded-xl border border-emerald-500/30 bg-slate-950/60 p-4">
          <div className="mb-2 flex items-center justify-between text-xs">
            <span className="font-medium text-emerald-300">Cleaned Output</span>
            <span className="font-mono text-emerald-400">
              {cleanedDuration?.toFixed(2)}s
            </span>
          </div>
          {isVideo ? (
            <video
              controls
              src={cleanedUrl}
              onPlay={() => setActiveSide('cleaned')}
              className="w-full rounded-lg bg-black"
            />
          ) : (
            <audio
              controls
              src={cleanedUrl}
              onPlay={() => setActiveSide('cleaned')}
              className="w-full"
            />
          )}
        </div>
      </div>
    </div>
  );
}
