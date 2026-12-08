import os
from pathlib import Path
from dotenv import load_dotenv
from app.core.config import settings

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def detect_device() -> str:
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


class AIModelConfig:
    vad_model_id: str = "snakers4/silero-vad"
    diarization_model_id: str = os.getenv(
        "DIARIZATION_MODEL_ID", "pyannote/speaker-diarization-3.1"
    )
    hf_token: str | None = os.getenv("HF_TOKEN")
    models_dir: Path = settings.models_dir
    sample_rate: int = 16000
    chunk_duration_seconds: float = float(os.getenv("CHUNK_DURATION_SECONDS", "300.0"))
    chunk_overlap_seconds: float = float(os.getenv("CHUNK_OVERLAP_SECONDS", "5.0"))
    interval_padding_seconds: float = float(os.getenv("INTERVAL_PADDING_SECONDS", "0.15"))
    merge_gap_seconds: float = float(os.getenv("MERGE_GAP_SECONDS", "0.25"))
    vad_threshold: float = float(os.getenv("VAD_THRESHOLD", "0.42"))
    vad_min_speech_ms: int = int(os.getenv("VAD_MIN_SPEECH_MS", "120"))
    vad_min_silence_ms: int = int(os.getenv("VAD_MIN_SILENCE_MS", "80"))
    vad_speech_pad_ms: int = int(os.getenv("VAD_SPEECH_PAD_MS", "60"))


ai_config = AIModelConfig()
