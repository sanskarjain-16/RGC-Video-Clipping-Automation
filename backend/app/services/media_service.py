import json
from pathlib import Path
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.file import FileMetadata
from app.utils.file_utils import remove_directory_safely, safe_resolve_child, validate_project_id

METADATA_FILENAME = "metadata.json"


def _metadata_path(file_id: str) -> Path:
    validate_project_id(file_id)
    return safe_resolve_child(settings.uploads_dir, file_id, METADATA_FILENAME)


def save_metadata(metadata: FileMetadata) -> None:
    path = _metadata_path(metadata.file_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(metadata.model_dump_json(indent=2), encoding="utf-8")


def load_metadata(file_id: str) -> FileMetadata:
    path = _metadata_path(file_id)
    if not path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project file not found.",
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    return FileMetadata(**data)


def get_original_file_path(file_id: str) -> Path:
    meta = load_metadata(file_id)
    project_dir = safe_resolve_child(settings.uploads_dir, file_id)
    candidate = safe_resolve_child(project_dir, meta.original_filename)
    if candidate.exists():
        return candidate
    for item in project_dir.iterdir():
        if item.is_file() and item.name != METADATA_FILENAME:
            return item
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Original media file not found.",
    )


def list_all_metadata() -> list[FileMetadata]:
    if not settings.uploads_dir.exists():
        return []
    items: list[FileMetadata] = []
    for entry in settings.uploads_dir.iterdir():
        if entry.is_dir():
            meta_file = entry / METADATA_FILENAME
            if meta_file.exists():
                try:
                    data = json.loads(meta_file.read_text(encoding="utf-8"))
                    items.append(FileMetadata(**data))
                except Exception:
                    continue
    items.sort(key=lambda m: m.created_at, reverse=True)
    return items


def delete_project_files(file_id: str) -> None:
    validate_project_id(file_id)
    upload_dir = safe_resolve_child(settings.uploads_dir, file_id)
    if not upload_dir.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project file not found.",
        )
    remove_directory_safely(upload_dir)
    remove_directory_safely(safe_resolve_child(settings.extracted_audio_dir, file_id))
    remove_directory_safely(safe_resolve_child(settings.temp_dir, file_id))
