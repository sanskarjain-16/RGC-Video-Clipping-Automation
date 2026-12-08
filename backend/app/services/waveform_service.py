import json
from pathlib import Path
import numpy as np
import soundfile as sf

from app.core.config import settings
from app.services.detection_service import _resolve_audio_source
from app.utils.file_utils import safe_resolve_child, validate_project_id


def get_waveform_peaks(file_id: str, num_peaks: int = 800) -> dict:
    """
    Generate or load cached downsampled peak amplitudes for an audio file.
    Reads in bounded chunks so large files are not loaded into memory at once.
    """
    validate_project_id(file_id)
    num_peaks = max(100, min(num_peaks, 4000))

    cache_path = safe_resolve_child(settings.temp_dir, file_id, f"waveform_{num_peaks}.json")
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    audio_path: Path = _resolve_audio_source(file_id)
    with sf.SoundFile(str(audio_path)) as f:
        total_frames = len(f)
        sr = f.samplerate
        duration = round(total_frames / sr, 6) if sr > 0 else 0.0

        if total_frames == 0:
            peaks = [0.0] * num_peaks
        else:
            frames_per_bin = max(1, total_frames // num_peaks)
            peaks: list[float] = []
            while len(peaks) < num_peaks:
                block = f.read(frames_per_bin, dtype="float32", always_2d=True)
                if len(block) == 0:
                    break
                mono = np.mean(np.abs(block), axis=1)
                peaks.append(round(float(np.max(mono)), 4))
            while len(peaks) < num_peaks:
                peaks.append(0.0)

    payload = {
        "file_id": file_id,
        "duration": duration,
        "sample_rate": sr,
        "peaks": peaks[:num_peaks],
    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(payload), encoding="utf-8")
    return payload
