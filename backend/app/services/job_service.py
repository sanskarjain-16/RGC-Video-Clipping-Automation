import asyncio
import logging
from datetime import datetime, timezone
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.job import JobStatusResponse
from app.services.detection_service import run_analysis_pipeline
from app.services.ffmpeg_service import FFmpegExecutionError, extract_audio_to_wav
from app.services.media_service import get_original_file_path, load_metadata, save_metadata
from app.utils.file_utils import generate_project_id, safe_resolve_child, validate_project_id

logger = logging.getLogger(__name__)

_jobs: dict[str, JobStatusResponse] = {}


def get_job(job_id: str) -> JobStatusResponse:
    validate_project_id(job_id)
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )
    return job


async def _run_extraction(job_id: str, file_id: str) -> None:
    job = _jobs[job_id]
    meta = load_metadata(file_id)

    job.status = "processing"
    job.progress = 20
    job.current_step = "Extracting audio stream with FFmpeg"
    meta.audio_extraction_status = "processing"
    save_metadata(meta)

    try:
        input_path = get_original_file_path(file_id)
        output_path = safe_resolve_child(
            settings.extracted_audio_dir, file_id, "extracted_audio.wav"
        )
        await asyncio.to_thread(extract_audio_to_wav, input_path, output_path)

        job.status = "completed"
        job.progress = 100
        job.current_step = "Audio extraction completed"
        job.completed_at = datetime.now(timezone.utc)

        meta.audio_extraction_status = "completed"
        save_metadata(meta)
    except FFmpegExecutionError as exc:
        logger.error("Extraction job %s failed: %s", job_id, exc)
        job.status = "failed"
        job.progress = 0
        job.current_step = "Audio extraction failed"
        job.error = str(exc)
        job.completed_at = datetime.now(timezone.utc)

        meta.audio_extraction_status = "failed"
        save_metadata(meta)
    except Exception as exc:
        logger.exception("Unexpected error in extraction job %s", job_id)
        job.status = "failed"
        job.progress = 0
        job.current_step = "Audio extraction failed"
        job.error = "Unexpected error during audio extraction."
        job.completed_at = datetime.now(timezone.utc)

        meta.audio_extraction_status = "failed"
        save_metadata(meta)


async def start_audio_extraction(file_id: str) -> JobStatusResponse:
    meta = load_metadata(file_id)
    job_id = generate_project_id()
    now = datetime.now(timezone.utc)

    if meta.media_type == "audio":
        meta.audio_extraction_status = "ready"
        meta.latest_job_id = job_id
        save_metadata(meta)
        job = JobStatusResponse(
            job_id=job_id,
            file_id=file_id,
            job_type="audio_extraction",
            status="completed",
            progress=100,
            current_step="Audio source already ready (extraction skipped)",
            created_at=now,
            completed_at=now,
        )
        _jobs[job_id] = job
        return job

    job = JobStatusResponse(
        job_id=job_id,
        file_id=file_id,
        job_type="audio_extraction",
        status="pending",
        progress=0,
        current_step="Queued for audio extraction",
        created_at=now,
    )
    _jobs[job_id] = job
    meta.audio_extraction_status = "pending"
    meta.latest_job_id = job_id
    save_metadata(meta)

    asyncio.create_task(_run_extraction(job_id, file_id))
    return job


async def _run_analysis(job_id: str, file_id: str) -> None:
    job = _jobs[job_id]
    job.status = "processing"
    job.progress = 20
    job.current_step = "Running AI voice detection & speaker diarization"

    try:
        await asyncio.to_thread(run_analysis_pipeline, file_id)
        job.status = "completed"
        job.progress = 100
        job.current_step = "AI analysis completed"
        job.completed_at = datetime.now(timezone.utc)
    except Exception as exc:
        logger.exception("Analysis job %s failed", job_id)
        job.status = "failed"
        job.progress = 0
        job.current_step = "AI analysis failed"
        job.error = str(exc)
        job.completed_at = datetime.now(timezone.utc)


async def start_analysis_job(file_id: str) -> JobStatusResponse:
    load_metadata(file_id)
    job_id = generate_project_id()
    now = datetime.now(timezone.utc)
    job = JobStatusResponse(
        job_id=job_id,
        file_id=file_id,
        job_type="analysis",
        status="pending",
        progress=0,
        current_step="Queued for AI analysis",
        created_at=now,
    )
    _jobs[job_id] = job
    asyncio.create_task(_run_analysis(job_id, file_id))
    return job
