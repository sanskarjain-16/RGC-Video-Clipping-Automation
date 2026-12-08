from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from app.core.config import settings
from app.schemas.export import ExportJobResponse
from app.services.export_job_service import (
    get_export_job,
    get_latest_export_job,
    start_export_job,
)
from app.utils.file_utils import safe_resolve_child

router = APIRouter(prefix="/files/{file_id}/export", tags=["export"])


@router.post("", response_model=ExportJobResponse)
async def create_export(file_id: str):
    return await start_export_job(file_id)


@router.get("", response_model=ExportJobResponse)
def latest_export(file_id: str):
    return get_latest_export_job(file_id)


@router.get("/{job_id}", response_model=ExportJobResponse)
def read_export_job(file_id: str, job_id: str):
    return get_export_job(file_id, job_id)


@router.get("/{job_id}/download")
def download_export(file_id: str, job_id: str):
    job = get_export_job(file_id, job_id)
    if job.status != "completed" or not job.output_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Export is not completed yet.",
        )
    out_path = safe_resolve_child(settings.exports_dir, file_id, job.output_filename)
    if not out_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exported file not found.",
        )
    return FileResponse(path=str(out_path), filename=job.output_filename)
