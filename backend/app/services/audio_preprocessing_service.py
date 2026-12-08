import math
from pathlib import Path
from typing import Iterator

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from app.ai.model_config import ai_config


def load_and_prepare_audio(wav_path: Path, target_sr: int = ai_config.sample_rate) -> tuple[np.ndarray, int, float]:
    """Load WAV, convert to mono float32, and resample to target_sr."""
    data, sr = sf.read(str(wav_path), dtype="float32", always_2d=True)
    mono = np.mean(data, axis=1)
    if sr != target_sr:
        gcd = math.gcd(sr, target_sr)
        mono = resample_poly(mono, target_sr // gcd, sr // gcd).astype(np.float32)
        sr = target_sr
    duration = round(len(mono) / sr, 6)
    return mono, sr, duration


def iter_audio_chunks(
    audio: np.ndarray,
    sample_rate: int,
    chunk_seconds: float = ai_config.chunk_duration_seconds,
    overlap_seconds: float = ai_config.chunk_overlap_seconds,
) -> Iterator[tuple[np.ndarray, float]]:
    """Yield (chunk_array, start_offset_seconds) with overlapping boundaries."""
    total_samples = len(audio)
    chunk_samples = int(chunk_seconds * sample_rate)
    overlap_samples = int(overlap_seconds * sample_rate)

    if total_samples <= chunk_samples or chunk_samples <= overlap_samples:
        yield audio, 0.0
        return

    step = chunk_samples - overlap_samples
    start = 0
    while start < total_samples:
        end = min(start + chunk_samples, total_samples)
        yield audio[start:end], start / sample_rate
        if end >= total_samples:
            break
        start += step
