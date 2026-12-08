from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.schemas.file import FileMetadata
from app.services.ffmpeg_service import FFmpegExecutionError, MediaValidationError, probe_media
from app.services.media_service import save_metadata
from app.utils.file_utils import (
    generate_project_id,
    remove_directory_safely,
    safe_resolve_child,
    sanitize_filename,
)


async def handle_file_upload(file: UploadFile) -> FileMetadata:
    sanitized_name = sanitize_filename(file.filename or "upload")
    ext = Path(sanitized_name).suffix.lower()
    allowed = settings.supported_audio_extensions | settings.supported_video_extensions

    if ext not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext or 'unknown'}'.",
        )

    file_id = generate_project_id()
    project_upload_dir = safe_resolve_child(settings.uploads_dir, file_id)
    project_upload_dir.mkdir(parents=True, exist_ok=True)
    dest_path = safe_resolve_child(project_upload_dir, sanitized_name)

    total_bytes = 0
    try:
        with dest_path.open("wb") as out:
            while True:
                chunk = await file.read(settings.upload_chunk_size_bytes)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > settings.max_upload_size_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="Uploaded file exceeds the maximum allowed size.",
                    )
                out.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
            )

        probe = probe_media(dest_path)
    except HTTPException:
        remove_directory_safely(project_upload_dir)
        raise
    except MediaValidationError as exc:
        remove_directory_safely(project_upload_dir)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except FFmpegExecutionError as exc:
        remove_directory_safely(project_upload_dir)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        remove_directory_safely(project_upload_dir)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process uploaded file.",
        ) from exc

    media_type = probe["media_type"]
    extraction_status = "ready" if media_type == "audio" else "pending"

    metadata = FileMetadata(
        file_id=file_id,
        original_filename=sanitized_name,
        media_type=media_type,
        format=probe["format"],
        file_size=total_bytes,
        duration=probe["duration"],
        audio_codec=probe["audio_codec"],
        video_codec=probe["video_codec"],
        resolution=probe["resolution"],
        frame_rate=probe["frame_rate"],
        upload_status="uploaded",
        audio_extraction_status=extraction_status,
        created_at=datetime.now(timezone.utc),
    )
    save_metadata(metadata)
    return metadata
