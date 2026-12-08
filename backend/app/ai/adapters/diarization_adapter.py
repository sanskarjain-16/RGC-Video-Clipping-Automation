import logging
import os
from typing import Any

from app.ai.model_config import ai_config, detect_device

logger = logging.getLogger(__name__)


class DiarizationWeightsMissingError(Exception):
    """Raised when pyannote weights are not cached locally and no HF_TOKEN is set."""


class DiarizationAdapter:
    """Lazy-loading adapter for pyannote.audio diarization pipeline."""

    def __init__(self) -> None:
        self._pipeline: Any = None
        self._device: str = "cpu"

    @property
    def is_loaded(self) -> bool:
        return self._pipeline is not None

    def load(self) -> None:
        if self._pipeline is not None:
            return
        import torch
        from pyannote.audio import Pipeline

        self._device = detect_device()
        cache_dir = ai_config.models_dir / "pyannote"
        cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("HF_HOME", str(cache_dir))

        token = ai_config.hf_token
        try:
            self._pipeline = Pipeline.from_pretrained(
                ai_config.diarization_model_id,
                token=token,
                cache_dir=str(cache_dir),
            )
        except Exception as exc:
            msg = str(exc)
            if "401" in msg or "token" in msg.lower() or "gated" in msg.lower():
                raise DiarizationWeightsMissingError(
                    "pyannote diarization weights are not cached locally and require a valid HF_TOKEN."
                ) from exc
            raise

        if self._pipeline is None:
            raise DiarizationWeightsMissingError(
                "Unable to load pyannote diarization pipeline. Ensure weights are cached or HF_TOKEN is set."
            )

        self._pipeline.to(torch.device(self._device))
        logger.info("pyannote diarization pipeline loaded on %s", self._device)

    def diarize(self, waveform_tensor: Any, sample_rate: int = 16000) -> list[dict[str, Any]]:
        self.load()
        diarization = self._pipeline(
            {"waveform": waveform_tensor, "sample_rate": sample_rate}
        )
        annotation = getattr(diarization, "speaker_diarization", diarization)
        turns: list[dict[str, Any]] = []
        for turn, _, speaker in annotation.itertracks(yield_label=True):
            turns.append(
                {
                    "start": float(turn.start),
                    "end": float(turn.end),
                    "speaker_id": str(speaker),
                }
            )
        return turns
