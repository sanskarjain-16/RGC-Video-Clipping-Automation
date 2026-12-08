import logging
import os
from typing import Any

import numpy as np

from app.ai.model_config import ai_config, detect_device

logger = logging.getLogger(__name__)


class EmbeddingWeightsMissingError(Exception):
    """Raised when speaker embedding weights are not cached locally and no HF_TOKEN is set."""


class EmbeddingAdapter:
    """Lazy-loading adapter for pyannote speaker embedding model."""

    def __init__(self) -> None:
        self._inference: Any = None
        self._device: str = "cpu"

    @property
    def is_loaded(self) -> bool:
        return self._inference is not None

    def load(self) -> None:
        if self._inference is not None:
            return
        import torch
        from pyannote.audio import Inference, Model

        self._device = detect_device()
        cache_dir = ai_config.models_dir / "pyannote"
        cache_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("HF_HOME", str(cache_dir))

        model_id = os.getenv(
            "EMBEDDING_MODEL_ID", "pyannote/wespeaker-voxceleb-resnet34-LM"
        )
        token = ai_config.hf_token
        try:
            model = Model.from_pretrained(
                model_id,
                token=token,
                cache_dir=str(cache_dir),
            )
            self._inference = Inference(
                model,
                window="whole",
                device=torch.device(self._device),
            )
        except Exception as exc:
            msg = str(exc)
            if "401" in msg or "token" in msg.lower() or "gated" in msg.lower():
                raise EmbeddingWeightsMissingError(
                    "Speaker embedding weights are not cached locally and require a valid HF_TOKEN."
                ) from exc
            raise

        logger.info("Speaker embedding model (%s) loaded on %s", model_id, self._device)

    def extract_embedding(
        self, waveform_tensor: Any, sample_rate: int = 16000
    ) -> list[float]:
        """Extract an L2-normalized speaker embedding from a 1D or 2D waveform tensor."""
        self.load()
        import torch

        if waveform_tensor.ndim == 1:
            waveform_tensor = waveform_tensor.unsqueeze(0)
        elif waveform_tensor.ndim == 2 and waveform_tensor.shape[0] > 1:
            waveform_tensor = waveform_tensor.mean(dim=0, keepdim=True)

        if not isinstance(waveform_tensor, torch.Tensor):
            waveform_tensor = torch.tensor(waveform_tensor, dtype=torch.float32)

        emb = self._inference({"waveform": waveform_tensor, "sample_rate": sample_rate})
        vec = np.asarray(emb, dtype=np.float32).flatten()
        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec = vec / norm
        return vec.tolist()
