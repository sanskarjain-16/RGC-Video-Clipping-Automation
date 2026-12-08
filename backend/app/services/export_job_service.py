import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.export import ExportJobResponse
from app.services.media_cutting_service import execute_media_cut, validate_export_preconditions
from app.utils.file_utils import generate_project_id, safe_resolve_child, validate_project_id

logger = logging.getLogger(__name__)
EXPORT_JOBS_FILENAME = "export_jobs.json"


def _jobs_path(file_id: str) -> Path:
    validate_project_id(file_id)
    return safe_resolve_child(settings.exports_dir, file_id, EXPORT_JOBS_FILENAME)


def _load_jobs(file_id: str) -> list[dict]:
    path = _jobs_path(file_id)
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _save_jobs(file_id: str, jobs: list[dict]) -> None:
    path = _jobs_path(file_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _update_job(file_id: str, job: ExportJobResponse) -> None:
    jobs = _load_jobs(file_id)
    for i, item in enumerate(jobs):
        if item["job_id"] == job.job_id:
            jobs[i] = json.loads(job.model_dump_json())
            break
    else:
        jobs.append(json.loads(job.model_dump_json()))
    _save_jobs(file_id, jobs)


def get_latest_export_job(file_id: str) -> ExportJobResponse:
    jobs = _load_jobs(file_id)
    if not jobs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No export jobs found for this file.",
        )
    return ExportJobResponse(**jobs[-1])


def get_export_job(file_id: str, job_id: str) -> ExportJobResponse:
    validate_project_id(job_id)
    for item in _load_jobs(file_id):
        if item["job_id"] == job_id:
            return ExportJobResponse(**item)
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Export job not found.",
    )


async def _run_export(file_id: str, job: ExportJobResponse) -> None:
    job.status = "processing"
    job.progress = 25
    job.current_step = "Cutting and concatenating retained segments with FFmpeg"
    _update_job(file_id, job)

    try:
        out_name, out_dur = await asyncio.to_thread(execute_media_cut, file_id, job.job_id)
        job.status = "completed"
        job.progress = 100
        job.current_step = "Export completed and validated"
        job.output_filename = out_name
        job.output_duration = out_dur
        job.completed_at = datetime.now(timezone.utc)
        _update_job(file_id, job)
    except Exception as exc:
        logger.error("Export job %s failed: %s", job.job_id, exc)
        job.status = "failed"
        job.progress = 0
        job.current_step = "Export failed"
        job.error = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        _update_job(file_id, job)


async def start_export_job(file_id: str) -> ExportJobResponse:
    validate_export_preconditions(file_id)

    for item in _load_jobs(file_id):
        if item["status"] in ("pending", "processing"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An export job is already in progress for this file.",
            )

    job = ExportJobResponse(
        job_id=generate_project_id(),
        file_id=file_id,
        status="pending",
        progress=0,
        current_step="Queued for media export",
        created_at=datetime.now(timezone.utc),
    )
    _update_job(file_id, job)
    asyncio.create_task(_run_export(file_id, job))
    return job
