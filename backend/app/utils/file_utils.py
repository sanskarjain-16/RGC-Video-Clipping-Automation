import re
import shutil
import uuid
from pathlib import Path
from fastapi import HTTPException, status


UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def generate_project_id() -> str:
    return str(uuid.uuid4())


def validate_project_id(project_id: str) -> str:
    if not UUID_PATTERN.match(project_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid project ID format.",
        )
    return project_id


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters while preserving extension."""
    base = Path(filename or "upload").name
    sanitized = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    if not sanitized:
        return "upload"
    return sanitized[:200]


def safe_resolve_child(parent: Path, *parts: str) -> Path:
    """Resolve a child path and ensure it stays strictly inside parent."""
    resolved_parent = parent.resolve()
    candidate = resolved_parent.joinpath(*parts).resolve()
    if resolved_parent not in candidate.parents and candidate != resolved_parent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid path resolution.",
        )
    return candidate


def remove_directory_safely(target: Path) -> None:
    if target.exists() and target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
