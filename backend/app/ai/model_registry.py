from dataclasses import dataclass
from typing import Literal, Optional


@dataclass
class ModelInfo:
    name: str
    model_id: str
    purpose: str
    license: str
    requires_token: bool
    status: Literal["not_loaded", "ready", "missing_weights", "error"] = "not_loaded"
    device: str = "cpu"
    error: Optional[str] = None


MODEL_REGISTRY: dict[str, ModelInfo] = {
    "vad": ModelInfo(
        name="Silero VAD",
        model_id="snakers4/silero-vad",
        purpose="Voice Activity Detection (speech vs. non-speech)",
        license="MIT",
        requires_token=False,
    ),
    "diarization": ModelInfo(
        name="pyannote.audio Diarization",
        model_id="pyannote/speaker-diarization-3.1",
        purpose="Speaker diarization and overlapping speech detection",
        license="MIT (code) / Gated HF model terms",
        requires_token=True,
    ),
    "embedding": ModelInfo(
        name="WeSpeaker ResNet34-LM",
        model_id="pyannote/wespeaker-voxceleb-resnet34-LM",
        purpose="Speaker embedding extraction for voice enrollment and verification",
        license="MIT / Apache-2.0",
        requires_token=False,
    ),
}
