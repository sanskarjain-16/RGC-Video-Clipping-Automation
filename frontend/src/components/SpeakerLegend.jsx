export default function SpeakerLegend({ speakers, dominantSpeaker, speakerMap }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-white">Detected Speakers</h3>
        {dominantSpeaker?.is_uncertain && (
          <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-xs font-medium text-amber-300">
            Dominant Speaker Uncertain — Manual Review Required
          </span>
        )}
      </div>

      <div className="mt-3 flex flex-wrap gap-3">
        {speakers.map((spk) => {
          const info = speakerMap[spk.speaker_id] || {
            label: spk.speaker_id,
            color: '#94a3b8',
            isDominant: false,
          };
          return (
            <div
              key={spk.speaker_id}
              className="flex items-center gap-2 rounded-xl border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs"
            >
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: info.color }}
              />
              <span className="font-medium text-white">{info.label}</span>
              <span className="text-slate-400">
                ({spk.total_duration.toFixed(1)}s, {spk.turn_count} turns)
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
