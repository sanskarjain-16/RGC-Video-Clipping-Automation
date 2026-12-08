from fastapi import APIRouter, File, UploadFile, status

from app.schemas.file import FileMetadata
from app.services.upload_service import handle_file_upload

router = APIRouter(prefix="/files", tags=["files"])


@router.post("/upload", response_model=FileMetadata, status_code=status.HTTP_201_CREATED)
async def upload_file(file: UploadFile = File(...)):
    return await handle_file_upload(file)
