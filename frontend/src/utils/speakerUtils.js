const SPEAKER_COLORS = [
  '#3b82f6', // Main Speaker - Blue
  '#f59e0b', // Background 1 - Amber
  '#ec4899', // Background 2 - Pink
  '#10b981', // Background 3 - Emerald
  '#8b5cf6', // Background 4 - Violet
];

export function buildSpeakerMap(speakers = [], dominantSpeakerId = null) {
  const map = {};
  let bgIndex = 1;
  for (const spk of speakers) {
    const isDom = spk.speaker_id === dominantSpeakerId || spk.is_dominant;
    if (isDom) {
      map[spk.speaker_id] = {
        label: 'Main Speaker',
        color: SPEAKER_COLORS[0],
        isDominant: true,
      };
    } else {
      map[spk.speaker_id] = {
        label: `Background Speaker ${bgIndex}`,
        color: SPEAKER_COLORS[bgIndex % SPEAKER_COLORS.length],
        isDominant: false,
      };
      bgIndex += 1;
    }
  }
  return map;
}

export function formatTimestamp(seconds) {
  if (seconds == null || Number.isNaN(seconds)) return '0:00.00';
  const mins = Math.floor(seconds / 60);
  const secs = (seconds % 60).toFixed(2).padStart(5, '0');
  return `${mins}:${secs}`;
}
