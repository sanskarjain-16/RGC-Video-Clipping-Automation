from typing import Any

from app.ai.model_config import ai_config
from app.schemas.analysis import DetectionInterval, DominantSpeakerInfo
from app.utils.file_utils import generate_project_id


def generate_background_intervals(
    annotated_turns: list[dict[str, Any]],
    dominant_info: DominantSpeakerInfo,
    media_duration: float,
    padding: float = ai_config.interval_padding_seconds,
    merge_gap: float = ai_config.merge_gap_seconds,
) -> list[DetectionInterval]:
    """Generate padded, merged, and clamped DetectionInterval objects."""
    if not annotated_turns or media_duration <= 0:
        return []

    sorted_turns = sorted(annotated_turns, key=lambda t: t["start"])
    merged: list[dict[str, Any]] = []

    for t in sorted_turns:
        start = max(0.0, round(t["start"] - padding, 4))
        end = min(media_duration, round(t["end"] + padding, 4))
        if end <= start:
            continue

        if merged and start <= merged[-1]["end"] + merge_gap:
            merged[-1]["end"] = max(merged[-1]["end"], end)
            merged[-1]["is_overlap"] = merged[-1]["is_overlap"] or t["is_overlap"]
            if t["is_overlap"]:
                merged[-1]["reason"] = "overlapping_speech"
        else:
            merged.append(
                {
                    "start": start,
                    "end": end,
                    "speaker_id": t["speaker_id"],
                    "is_overlap": t["is_overlap"],
                    "reason": t["reason"],
                }
            )

    intervals: list[DetectionInterval] = []
    for item in merged:
        dur = item["end"] - item["start"]
        if dominant_info.is_uncertain:
            confidence = "low"
        elif dur >= 0.4:
            confidence = "high"
        else:
            confidence = "medium"

        intervals.append(
            DetectionInterval(
                id=generate_project_id(),
                start=item["start"],
                end=item["end"],
                speaker_id=item["speaker_id"],
                classification="background",
                is_overlap=item["is_overlap"],
                confidence=confidence,
                status="pending",
                reason=item["reason"],
            )
        )
    return intervals
