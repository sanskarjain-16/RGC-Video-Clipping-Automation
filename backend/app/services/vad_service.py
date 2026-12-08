import numpy as np
import torch

from app.ai.model_manager import model_manager
from app.services.audio_preprocessing_service import iter_audio_chunks


def detect_speech_segments(audio: np.ndarray, sample_rate: int = 16000) -> list[dict[str, float]]:
    """Run Silero VAD across audio chunks and merge overlapping speech regions."""
    model_manager.ensure_vad_ready()
    raw_segments: list[dict[str, float]] = []

    for chunk, offset in iter_audio_chunks(audio, sample_rate):
        tensor = torch.from_numpy(chunk)
        segs = model_manager.vad.detect_speech(tensor, sample_rate=sample_rate)
        for seg in segs:
            raw_segments.append(
                {
                    "start": round(seg["start"] + offset, 4),
                    "end": round(seg["end"] + offset, 4),
                }
            )

    if not raw_segments:
        return []

    raw_segments.sort(key=lambda s: s["start"])
    merged: list[dict[str, float]] = [raw_segments[0]]
    for seg in raw_segments[1:]:
        if seg["start"] <= merged[-1]["end"] + 0.05:
            merged[-1]["end"] = max(merged[-1]["end"], seg["end"])
        else:
            merged.append(seg)
    return merged
