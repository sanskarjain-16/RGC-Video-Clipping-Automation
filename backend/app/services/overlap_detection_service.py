from typing import Any


def detect_overlaps(
    turns: list[dict[str, Any]], dominant_speaker_id: str | None
) -> list[dict[str, Any]]:
    """
    Identify non-dominant turns and mark whether they overlap with the dominant speaker.
    Per product rule, when main and background speakers overlap, the entire overlapping
    interval is marked as a cut candidate.
    """
    if not dominant_speaker_id:
        return [
            {**t, "is_overlap": False, "reason": "uncertain_dominant_speaker"}
            for t in turns
        ]

    dominant_turns = [t for t in turns if t["speaker_id"] == dominant_speaker_id]
    non_dominant = [t for t in turns if t["speaker_id"] != dominant_speaker_id]

    annotated: list[dict[str, Any]] = []
    for t in non_dominant:
        overlaps = any(
            max(t["start"], dt["start"]) < min(t["end"], dt["end"])
            for dt in dominant_turns
        )
        annotated.append(
            {
                **t,
                "is_overlap": overlaps,
                "reason": "overlapping_speech" if overlaps else "non_dominant_speaker",
            }
        )
    return annotated
