from typing import Any
import numpy as np
import torch
from scipy.optimize import linear_sum_assignment

from app.ai.model_manager import model_manager
from app.services.audio_preprocessing_service import iter_audio_chunks


MIN_RECONCILIATION_OVERLAP_SECONDS = 0.5
MIN_RECONCILIATION_SHARE = 0.5


def _intersection_seconds(a: dict[str, Any], b: dict[str, Any]) -> float:
    return max(0.0, min(float(a["end"]), float(b["end"])) - max(float(a["start"]), float(b["start"])))


def _reconcile_chunk_speakers(
    previous_turns: list[dict[str, Any]],
    current_turns: list[dict[str, Any]],
    overlap_start: float,
    overlap_end: float,
    chunk_index: int,
) -> list[dict[str, Any]]:
    """Map current chunk labels to prior global IDs only when overlap evidence is strong."""
    if not current_turns:
        return []

    current_ids = sorted({str(turn["speaker_id"]) for turn in current_turns})
    previous_ids = sorted({
        str(turn["speaker_id"])
        for turn in previous_turns
        if float(turn["end"]) > overlap_start and float(turn["start"]) < overlap_end
    })

    weights = np.zeros((len(previous_ids), len(current_ids)), dtype=np.float64)
    previous_totals = np.zeros(len(previous_ids), dtype=np.float64)
    current_totals = np.zeros(len(current_ids), dtype=np.float64)
    previous_index = {speaker_id: i for i, speaker_id in enumerate(previous_ids)}
    current_index = {speaker_id: i for i, speaker_id in enumerate(current_ids)}

    for old_turn in previous_turns:
        old_id = str(old_turn["speaker_id"])
        if old_id not in previous_index:
            continue
        old_start = max(float(old_turn["start"]), overlap_start)
        old_end = min(float(old_turn["end"]), overlap_end)
        if old_end <= old_start:
            continue
        old_clip = {"start": old_start, "end": old_end}
        previous_totals[previous_index[old_id]] += old_end - old_start

        for new_turn in current_turns:
            new_id = str(new_turn["speaker_id"])
            new_start = max(float(new_turn["start"]), overlap_start)
            new_end = min(float(new_turn["end"]), overlap_end)
            if new_end <= new_start:
                continue
            new_clip = {"start": new_start, "end": new_end}
            duration = _intersection_seconds(old_clip, new_clip)
            if duration:
                weights[previous_index[old_id], current_index[new_id]] += duration

    for new_turn in current_turns:
        new_id = str(new_turn["speaker_id"])
        new_start = max(float(new_turn["start"]), overlap_start)
        new_end = min(float(new_turn["end"]), overlap_end)
        if new_end > new_start:
            current_totals[current_index[new_id]] += new_end - new_start

    mapping: dict[str, str] = {}
    if weights.size:
        old_rows, new_cols = linear_sum_assignment(-weights)
        for old_i, new_i in zip(old_rows.tolist(), new_cols.tolist()):
            shared = float(weights[old_i, new_i])
            if shared < MIN_RECONCILIATION_OVERLAP_SECONDS:
                continue
            old_share = shared / previous_totals[old_i] if previous_totals[old_i] else 0.0
            new_share = shared / current_totals[new_i] if current_totals[new_i] else 0.0
            if old_share >= MIN_RECONCILIATION_SHARE and new_share >= MIN_RECONCILIATION_SHARE:
                mapping[current_ids[new_i]] = previous_ids[old_i]

    reconciled: list[dict[str, Any]] = []
    for turn in current_turns:
        local_id = str(turn["speaker_id"])
        global_id = mapping.get(local_id, f"CHUNK_{chunk_index}_{local_id}")
        reconciled.append({**turn, "speaker_id": global_id})
    return reconciled


def _deduplicate_boundary_turns(turns: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge duplicate same-speaker turns emitted for the shared chunk boundary."""
    ordered = sorted(turns, key=lambda item: (float(item["start"]), float(item["end"])))
    result: list[dict[str, Any]] = []
    for turn in ordered:
        candidate = {**turn}
        if result and result[-1]["speaker_id"] == candidate["speaker_id"]:
            previous = result[-1]
            overlap = _intersection_seconds(previous, candidate)
            shorter = min(
                float(previous["end"]) - float(previous["start"]),
                float(candidate["end"]) - float(candidate["start"]),
            )
            if shorter > 0 and overlap / shorter >= 0.5:
                previous["start"] = round(min(float(previous["start"]), float(candidate["start"])), 4)
                previous["end"] = round(max(float(previous["end"]), float(candidate["end"])), 4)
                continue
        result.append(candidate)
    return result


def diarize_audio(audio: np.ndarray, sample_rate: int = 16000) -> list[dict[str, Any]]:
    """Diarize chunks and reconcile speaker labels using their shared audio overlap.

    A label is carried across chunks only when the same speaker accounts for at
    least half of both speakers' speech in the shared region and at least 0.5s
    of speech overlaps. Unmatched labels are namespaced by chunk to avoid
    accidentally treating unrelated speakers as the same person.
    """
    model_manager.ensure_diarization_ready()
    all_turns: list[dict[str, Any]] = []
    previous_chunk_turns: list[dict[str, Any]] = []
    previous_chunk_start = 0.0
    previous_chunk_end = 0.0

    for chunk_index, (chunk, offset) in enumerate(iter_audio_chunks(audio, sample_rate)):
        waveform = torch.from_numpy(chunk).unsqueeze(0)
        local_turns = model_manager.diarization.diarize(waveform, sample_rate=sample_rate)
        current_turns = [
            {
                "start": round(float(turn["start"]) + offset, 4),
                "end": round(float(turn["end"]) + offset, 4),
                "speaker_id": str(turn["speaker_id"]),
            }
            for turn in local_turns
        ]
        chunk_end = offset + len(chunk) / sample_rate

        if chunk_index == 0:
            reconciled_turns = current_turns
        else:
            overlap_start = max(previous_chunk_start, offset)
            overlap_end = min(previous_chunk_end, chunk_end)
            reconciled_turns = _reconcile_chunk_speakers(
                previous_chunk_turns,
                current_turns,
                overlap_start,
                overlap_end,
                chunk_index,
            )

        all_turns.extend(reconciled_turns)
        previous_chunk_turns = reconciled_turns
        previous_chunk_start = offset
        previous_chunk_end = chunk_end

    return _deduplicate_boundary_turns(all_turns)
