from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from app.ai.model_manager import model_manager
from app.schemas.analysis import AnalysisResult, ModelStatusResponse, SpeakerSummary
from app.schemas.job import JobStatusResponse
from app.services.detection_service import _resolve_audio_source, load_analysis
from app.services.job_service import start_analysis_job
from app.services.media_service import get_original_file_path
from app.services.waveform_service import get_waveform_peaks

router = APIRouter(tags=["analysis"])


@router.post("/files/{file_id}/analyze", response_model=JobStatusResponse)
async def analyze_file(file_id: str):
    return await start_analysis_job(file_id)


@router.get("/files/{file_id}/analysis", response_model=AnalysisResult)
def get_analysis(file_id: str):
    return load_analysis(file_id)


@router.get("/files/{file_id}/speakers", response_model=list[SpeakerSummary])
def get_speakers(file_id: str):
    return load_analysis(file_id).speakers


@router.get("/models/status", response_model=ModelStatusResponse)
def get_models_status():
    return model_manager.get_status()


@router.get("/files/{file_id}/waveform")
def get_waveform(file_id: str, peaks: int = Query(default=800, ge=100, le=4000)):
    return get_waveform_peaks(file_id, num_peaks=peaks)


@router.get("/files/{file_id}/audio")
def stream_audio(file_id: str):
    audio_path = _resolve_audio_source(file_id)
    return FileResponse(path=str(audio_path), filename=audio_path.name)


@router.get("/files/{file_id}/media")
def stream_original_media(file_id: str):
    orig_path = get_original_file_path(file_id)
    return FileResponse(path=str(orig_path), filename=orig_path.name)
