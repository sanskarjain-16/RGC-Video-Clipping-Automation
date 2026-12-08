import logging
from app.ai.adapters.diarization_adapter import DiarizationAdapter, DiarizationWeightsMissingError
from app.ai.adapters.embedding_adapter import EmbeddingAdapter, EmbeddingWeightsMissingError
from app.ai.adapters.vad_adapter import VADAdapter
from app.ai.model_config import detect_device
from app.ai.model_registry import MODEL_REGISTRY

logger = logging.getLogger(__name__)


class ModelManager:
    def __init__(self) -> None:
        self.vad = VADAdapter()
        self.diarization = DiarizationAdapter()
        self.embedding = EmbeddingAdapter()

    def get_status(self) -> dict:
        device = detect_device()
        vad_info = MODEL_REGISTRY["vad"]
        diar_info = MODEL_REGISTRY["diarization"]
        emb_info = MODEL_REGISTRY["embedding"]

        vad_info.device = device
        vad_info.status = "ready" if self.vad.is_loaded else "not_loaded"

        diar_info.device = device
        if self.diarization.is_loaded:
            diar_info.status = "ready"
        elif not diar_info.requires_token:
            diar_info.status = "not_loaded"

        emb_info.device = device
        if self.embedding.is_loaded:
            emb_info.status = "ready"

        return {
            "device": device,
            "models": {
                "vad": {
                    "name": vad_info.name,
                    "model_id": vad_info.model_id,
                    "status": vad_info.status,
                    "license": vad_info.license,
                    "requires_token": vad_info.requires_token,
                    "error": vad_info.error,
                },
                "diarization": {
                    "name": diar_info.name,
                    "model_id": diar_info.model_id,
                    "status": diar_info.status,
                    "license": diar_info.license,
                    "requires_token": diar_info.requires_token,
                    "error": diar_info.error,
                },
                "embedding": {
                    "name": emb_info.name,
                    "model_id": emb_info.model_id,
                    "status": emb_info.status,
                    "license": emb_info.license,
                    "requires_token": emb_info.requires_token,
                    "error": emb_info.error,
                },
            },
        }

    def ensure_vad_ready(self) -> None:
        try:
            self.vad.load()
            MODEL_REGISTRY["vad"].status = "ready"
            MODEL_REGISTRY["vad"].error = None
        except Exception as exc:
            MODEL_REGISTRY["vad"].status = "error"
            MODEL_REGISTRY["vad"].error = str(exc)
            raise

    def ensure_diarization_ready(self) -> None:
        try:
            self.diarization.load()
            MODEL_REGISTRY["diarization"].status = "ready"
            MODEL_REGISTRY["diarization"].error = None
        except DiarizationWeightsMissingError as exc:
            MODEL_REGISTRY["diarization"].status = "missing_weights"
            MODEL_REGISTRY["diarization"].error = str(exc)
            raise
        except Exception as exc:
            MODEL_REGISTRY["diarization"].status = "error"
            MODEL_REGISTRY["diarization"].error = str(exc)
            raise

    def ensure_embedding_ready(self) -> None:
        try:
            self.embedding.load()
            MODEL_REGISTRY["embedding"].status = "ready"
            MODEL_REGISTRY["embedding"].error = None
        except EmbeddingWeightsMissingError as exc:
            MODEL_REGISTRY["embedding"].status = "missing_weights"
            MODEL_REGISTRY["embedding"].error = str(exc)
            raise
        except Exception as exc:
            MODEL_REGISTRY["embedding"].status = "error"
            MODEL_REGISTRY["embedding"].error = str(exc)
            raise


model_manager = ModelManager()
