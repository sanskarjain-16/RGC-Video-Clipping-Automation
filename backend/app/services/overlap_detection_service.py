from typing import Any


def detect_overlaps(
    turns: list[dict[str, Any]], dominant_speaker_id: str | None
) -> list[dict[str, Any]]:
    """
    Return non-primary speaker turns as removal candidates.

    Fail closed when the primary speaker is unknown: returning no candidates
    is safer than treating every detected speaker as background speech.
    Overlapping turns remain candidates for manual review, but callers must
    warn that primary speech may be present in the same time window.
    """
    if not dominant_speaker_id:
        return []

    dominant_turns = [t for t in turns if t["speaker_id"] == dominant_speaker_id]
    non_dominant = [t for t in turns if t["speaker_id"] != dominant_speaker_id]

    annotated: list[dict[str, Any]] = []
    for turn in non_dominant:
        overlaps = any(
            max(turn["start"], primary_turn["start"])
            < min(turn["end"], primary_turn["end"])
            for primary_turn in dominant_turns
        )
        annotated.append(
            {
                **turn,
                "is_overlap": overlaps,
                "reason": "overlapping_speech" if overlaps else "non_dominant_speaker",
            }
        )
    return annotated
