from fastapi import APIRouter

from app.schemas.file import DeleteFileResponse, FileListResponse, FileMetadata
from app.schemas.job import JobStatusResponse
from app.services.job_service import start_audio_extraction
from app.services.media_service import delete_project_files, list_all_metadata, load_metadata

router = APIRouter(prefix="/files", tags=["files"])


@router.get("", response_model=FileListResponse)
def list_files():
    return FileListResponse(files=list_all_metadata())


@router.get("/{file_id}", response_model=FileMetadata)
def get_file(file_id: str):
    return load_metadata(file_id)


@router.post("/{file_id}/extract-audio", response_model=JobStatusResponse)
async def extract_audio(file_id: str):
    return await start_audio_extraction(file_id)


@router.delete("/{file_id}", response_model=DeleteFileResponse)
def delete_file(file_id: str):
    delete_project_files(file_id)
    return DeleteFileResponse(
        file_id=file_id,
        deleted=True,
        message="Project and associated temporary files deleted.",
    )
