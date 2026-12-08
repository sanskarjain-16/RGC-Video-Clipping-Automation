from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel


class FileMetadata(BaseModel):
    file_id: str
    original_filename: str
    media_type: Literal["audio", "video"]
    format: str
    file_size: int
    duration: Optional[float] = None
    audio_codec: Optional[str] = None
    video_codec: Optional[str] = None
    resolution: Optional[str] = None
    frame_rate: Optional[float] = None
    upload_status: Literal["uploaded", "failed"] = "uploaded"
    audio_extraction_status: Literal["ready", "pending", "processing", "completed", "failed"] = "pending"
    latest_job_id: Optional[str] = None
    created_at: datetime


class FileListResponse(BaseModel):
    files: list[FileMetadata]


class DeleteFileResponse(BaseModel):
    file_id: str
    deleted: bool
    message: str
