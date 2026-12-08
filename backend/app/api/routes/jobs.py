from fastapi import APIRouter

from app.schemas.job import JobStatusResponse
from app.services.job_service import get_job

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobStatusResponse)
def get_job_status(job_id: str):
    return get_job(job_id)
