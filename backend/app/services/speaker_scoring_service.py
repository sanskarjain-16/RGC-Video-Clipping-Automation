from collections import defaultdict
from typing import Any

from app.schemas.analysis import DominantSpeakerInfo, SpeakerSummary


def _non_overlapping_duration(intervals: list[tuple[float, float]]) -> float:
    if not intervals:
        return 0.0
    sorted_iv = sorted(intervals, key=lambda x: x[0])
    total = 0.0
    cur_start, cur_end = sorted_iv[0]
    for s, e in sorted_iv[1:]:
        if s <= cur_end:
            cur_end = max(cur_end, e)
        else:
            total += cur_end - cur_start
            cur_start, cur_end = s, e
    total += cur_end - cur_start
    return round(total, 4)


def estimate_dominant_speaker(
    turns: list[dict[str, Any]],
) -> tuple[DominantSpeakerInfo, list[SpeakerSummary]]:
    """Estimate dominant speaker without double-counting overlapping turns."""
    if not turns:
        return (
            DominantSpeakerInfo(
                speaker_id=None,
                is_uncertain=True,
                reason="No speaker turns detected.",
            ),
            [],
        )

    speaker_intervals: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for t in turns:
        if t["end"] > t["start"]:
            speaker_intervals[t["speaker_id"]].append((t["start"], t["end"]))

    summaries: list[SpeakerSummary] = []
    for spk, ivs in speaker_intervals.items():
        dur = _non_overlapping_duration(ivs)
        summaries.append(
            SpeakerSummary(
                speaker_id=spk,
                total_duration=dur,
                turn_count=len(ivs),
                is_dominant=False,
            )
        )

    summaries.sort(key=lambda s: (s.total_duration, s.turn_count), reverse=True)

    if len(summaries) == 1:
        summaries[0].is_dominant = True
        return (
            DominantSpeakerInfo(
                speaker_id=summaries[0].speaker_id,
                is_uncertain=False,
                reason="Single speaker detected.",
            ),
            summaries,
        )

    top = summaries[0]
    second = summaries[1]
    if top.total_duration > 0 and (top.total_duration - second.total_duration) / top.total_duration < 0.15:
        return (
            DominantSpeakerInfo(
                speaker_id=top.speaker_id,
                is_uncertain=True,
                reason="Top two speakers have similar speaking duration; manual review required.",
            ),
            summaries,
        )

    top.is_dominant = True
    return (
        DominantSpeakerInfo(
            speaker_id=top.speaker_id,
            is_uncertain=False,
            reason="Highest speaking duration and turn consistency.",
        ),
        summaries,
    )
