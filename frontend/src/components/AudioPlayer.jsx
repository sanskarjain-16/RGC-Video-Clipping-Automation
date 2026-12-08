import { useEffect, useState } from 'react';
import { formatTimestamp } from '../utils/speakerUtils.js';

export default function AudioPlayer({ audioRef, duration, currentTime, onSeek }) {
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);

  useEffect(() => {
    const el = audioRef.current;
    if (!el) return;
    const onPlay = () => setPlaying(true);
    const onPause = () => setPlaying(false);
    el.addEventListener('play', onPlay);
    el.addEventListener('pause', onPause);
    el.addEventListener('ended', onPause);
    return () => {
      el.removeEventListener('play', onPlay);
      el.removeEventListener('pause', onPause);
      el.removeEventListener('ended', onPause);
    };
  }, [audioRef]);

  const togglePlay = () => {
    const el = audioRef.current;
    if (!el) return;
    if (el.paused) el.play();
    else el.pause();
  };

  const changeSpeed = (newSpeed) => {
    setSpeed(newSpeed);
    if (audioRef.current) {
      audioRef.current.playbackRate = newSpeed;
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <button
        type="button"
        onClick={togglePlay}
        className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500"
      >
        {playing ? 'Pause' : 'Play'}
      </button>

      <div className="text-xs font-mono text-slate-300">
        {formatTimestamp(currentTime)} / {formatTimestamp(duration)}
      </div>

      <input
        type="range"
        min={0}
        max={duration || 0}
        step={0.01}
        value={currentTime}
        onChange={(e) => onSeek(parseFloat(e.target.value))}
        className="h-1.5 flex-1 cursor-pointer accent-blue-500"
      />

      <div className="flex items-center gap-1">
        {[0.75, 1, 1.25, 1.5].map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => changeSpeed(s)}
            className={`rounded-md px-2 py-1 text-xs font-medium ${
              speed === s
                ? 'bg-violet-600 text-white'
                : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
            }`}
          >
            {s}x
          </button>
        ))}
      </div>
    </div>
  );
}
