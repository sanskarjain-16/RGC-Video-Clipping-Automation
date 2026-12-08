from typing import Any
import numpy as np
import torch

from app.ai.model_manager import model_manager
from app.services.audio_preprocessing_service import iter_audio_chunks


def diarize_audio(audio: np.ndarray, sample_rate: int = 16000) -> list[dict[str, Any]]:
    """Run speaker diarization across chunks and reconcile speaker labels."""
    model_manager.ensure_diarization_ready()
    all_turns: list[dict[str, Any]] = []

    for chunk, offset in iter_audio_chunks(audio, sample_rate):
        waveform = torch.from_numpy(chunk).unsqueeze(0)
        turns = model_manager.diarization.diarize(waveform, sample_rate=sample_rate)
        for turn in turns:
            all_turns.append(
                {
                    "start": round(turn["start"] + offset, 4),
                    "end": round(turn["end"] + offset, 4),
                    "speaker_id": turn["speaker_id"],
                }
            )

    all_turns.sort(key=lambda t: t["start"])
    return all_turns
