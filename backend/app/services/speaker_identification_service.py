from typing import Any, Optional

import numpy as np
import torch

from app.ai.model_manager import model_manager
from app.schemas.speaker_profile import (
    SpeakerIdentificationResult,
    SpeakerMatchCandidate,
    SpeakerProfile,
)
from app.services.speaker_profile_service import get_all_profiles_internal

# Calibrated cosine similarity thresholds for WeSpeaker ResNet34-LM embeddings.
# Treated as evidence alongside speech duration and margin over competing profiles.
MIN_SPEAKER_EVAL_SECONDS = 2.0
CONFIRMED_PRIMARY_THRESHOLD = 0.72
LIKELY_PRIMARY_THRESHOLD = 0.58
UNCERTAIN_THRESHOLD = 0.45
MIN_MARGIN_OVER_SECOND = 0.08


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def _extract_speaker_waveform(
    audio: torch.Tensor,
    sample_rate: int,
    turns: list[dict[str, Any]],
) -> tuple[Optional[torch.Tensor], float]:
    """Concatenate turns >= 0.8s for a speaker into a single waveform tensor."""
    chunks: list[torch.Tensor] = []
    total_sec = 0.0
    num_samples = audio.shape[-1]

    for t in turns:
        dur = float(t["end"]) - float(t["start"])
        if dur < 0.8:
            continue
        start_idx = max(0, int(float(t["start"]) * sample_rate))
        end_idx = min(num_samples, int(float(t["end"]) * sample_rate))
        if end_idx <= start_idx:
            continue
        seg = audio[..., start_idx:end_idx]
        if seg.ndim == 2:
            seg = seg.mean(dim=0)
        chunks.append(seg)
        total_sec += dur

    if not chunks:
        return None, 0.0
    return torch.cat(chunks, dim=-1), round(total_sec, 2)


def classify_speaker_match(
    speaker_id: str,
    evaluated_duration: float,
    candidates: list[SpeakerMatchCandidate],
) -> SpeakerIdentificationResult:
    if not candidates:
        return SpeakerIdentificationResult(
            speaker_id=speaker_id,
            status="Unknown Speaker",
            evaluated_duration_seconds=evaluated_duration,
            reason="No registered speaker profiles available for comparison.",
            candidates=[],
        )

    if evaluated_duration < MIN_SPEAKER_EVAL_SECONDS:
        return SpeakerIdentificationResult(
            speaker_id=speaker_id,
            status="Uncertain Identification",
            evaluated_duration_seconds=evaluated_duration,
            reason=(
                f"Insufficient speech duration ({evaluated_duration:.1f}s < "
                f"{MIN_SPEAKER_EVAL_SECONDS:.1f}s) for reliable speaker verification."
            ),
            candidates=candidates,
        )

    sorted_cands = sorted(candidates, key=lambda c: c.similarity, reverse=True)
    top = sorted_cands[0]
    second_sim = sorted_cands[1].similarity if len(sorted_cands) > 1 else 0.0
    margin = round(top.similarity - second_sim, 4)

    if top.similarity < UNCERTAIN_THRESHOLD:
        return SpeakerIdentificationResult(
            speaker_id=speaker_id,
            status="Unknown Speaker",
            similarity_score=round(top.similarity, 4),
            margin_over_second=margin,
            evaluated_duration_seconds=evaluated_duration,
            reason=f"Top similarity ({top.similarity:.2f}) is below unknown threshold ({UNCERTAIN_THRESHOLD:.2f}).",
            candidates=sorted_cands,
        )

    if len(sorted_cands) > 1 and margin < MIN_MARGIN_OVER_SECOND:
        return SpeakerIdentificationResult(
            speaker_id=speaker_id,
            status="Uncertain Identification",
            matched_profile_id=top.profile_id,
            matched_profile_name=top.profile_name,
            similarity_score=round(top.similarity, 4),
            margin_over_second=margin,
            evaluated_duration_seconds=evaluated_duration,
            reason=(
                f"Ambiguous match between '{top.profile_name}' ({top.similarity:.2f}) "
                f"and '{sorted_cands[1].profile_name}' ({second_sim:.2f})."
            ),
            candidates=sorted_cands,
        )

    if top.is_default_primary:
        if top.similarity >= CONFIRMED_PRIMARY_THRESHOLD:
            status_val = "Confirmed Primary Speaker"
            reason = f"Strong match to default primary profile '{top.profile_name}' ({top.similarity:.2f})."
        elif top.similarity >= LIKELY_PRIMARY_THRESHOLD:
            status_val = "Likely Primary Speaker"
            reason = f"Moderate match to default primary profile '{top.profile_name}' ({top.similarity:.2f})."
        else:
            status_val = "Uncertain Identification"
            reason = f"Borderline similarity ({top.similarity:.2f}) to default primary profile '{top.profile_name}'."
    else:
        if top.similarity >= LIKELY_PRIMARY_THRESHOLD:
            status_val = "Non-Primary Speaker"
            reason = f"Matched non-primary registered profile '{top.profile_name}' ({top.similarity:.2f})."
        else:
            status_val = "Uncertain Identification"
            reason = f"Low-confidence match ({top.similarity:.2f}) to '{top.profile_name}'."

    return SpeakerIdentificationResult(
        speaker_id=speaker_id,
        status=status_val,
        matched_profile_id=top.profile_id,
        matched_profile_name=top.profile_name,
        similarity_score=round(top.similarity, 4),
        margin_over_second=margin,
        evaluated_duration_seconds=evaluated_duration,
        reason=reason,
        candidates=sorted_cands,
    )


def identify_speakers(
    audio: torch.Tensor,
    sample_rate: int,
    turns: list[dict[str, Any]],
    profiles: Optional[list[SpeakerProfile]] = None,
) -> list[SpeakerIdentificationResult]:
    if not turns:
        return []

    registered = profiles if profiles is not None else get_all_profiles_internal()
    by_speaker: dict[str, list[dict[str, Any]]] = {}
    for turn in turns:
        by_speaker.setdefault(turn["speaker_id"], []).append(turn)

    results: list[SpeakerIdentificationResult] = []
    if not registered:
        for spk_id in sorted(by_speaker.keys()):
            results.append(classify_speaker_match(spk_id, 0.0, []))
        return results

    model_manager.ensure_embedding_ready()

    for spk_id in sorted(by_speaker.keys()):
        spk_wave, eval_dur = _extract_speaker_waveform(
            audio, sample_rate, by_speaker[spk_id]
        )
        if spk_wave is None or eval_dur < MIN_SPEAKER_EVAL_SECONDS:
            results.append(
                classify_speaker_match(
                    spk_id,
                    eval_dur,
                    [
                        SpeakerMatchCandidate(
                            profile_id=p.profile_id,
                            profile_name=p.name,
                            similarity=0.0,
                            is_default_primary=p.is_default_primary,
                        )
                        for p in registered
                    ],
                )
            )
            continue

        emb = model_manager.embedding.extract_embedding(
            spk_wave, sample_rate=sample_rate
        )
        candidates = [
            SpeakerMatchCandidate(
                profile_id=p.profile_id,
                profile_name=p.name,
                similarity=round(cosine_similarity(emb, p.embedding), 4),
                is_default_primary=p.is_default_primary,
            )
            for p in registered
        ]
        results.append(classify_speaker_match(spk_id, eval_dur, candidates))

    return results
