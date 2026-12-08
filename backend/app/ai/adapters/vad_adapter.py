import logging
from typing import Any

from app.ai.model_config import ai_config, detect_device

logger = logging.getLogger(__name__)


class VADAdapter:
    """Lazy-loading adapter for Silero VAD."""

    def __init__(self) -> None:
        self._model: Any = None
        self._device: str = "cpu"

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if self._model is not None:
            return
        from silero_vad import load_silero_vad

        self._device = detect_device()
        ai_config.models_dir.mkdir(parents=True, exist_ok=True)
        self._model = load_silero_vad(onnx=False)
        logger.info("Silero VAD loaded on %s", self._device)

    def detect_speech(self, audio_tensor: Any, sample_rate: int = 16000) -> list[dict[str, float]]:
        self.load()
        from silero_vad import get_speech_timestamps

        timestamps = get_speech_timestamps(
            audio_tensor,
            self._model,
            sampling_rate=sample_rate,
            threshold=ai_config.vad_threshold,
            min_speech_duration_ms=ai_config.vad_min_speech_ms,
            min_silence_duration_ms=ai_config.vad_min_silence_ms,
            speech_pad_ms=ai_config.vad_speech_pad_ms,
            return_seconds=True,
        )
        return [
            {"start": float(seg["start"]), "end": float(seg["end"])}
            for seg in timestamps
        ]
