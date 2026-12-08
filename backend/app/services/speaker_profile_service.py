import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile, status

from app.ai.model_manager import model_manager
from app.core.config import settings
from app.schemas.speaker_profile import (
    SpeakerProfile,
    SpeakerProfileListResponse,
    SpeakerProfilePublic,
    SpeakerProfileUpdate,
)
from app.services.audio_preprocessing_service import load_and_prepare_audio
from app.services.vad_service import detect_speech_segments

PROFILES_FILENAME = "profiles.json"
MIN_ENROLLMENT_SPEECH_SECONDS = 10.0
RECOMMENDED_ENROLLMENT_SPEECH_SECONDS = 30.0
MAX_ENROLLMENT_FILE_BYTES = 200 * 1024 * 1024  # 200 MB


def _profiles_file_path() -> Path:
    settings.speaker_profiles_dir.mkdir(parents=True, exist_ok=True)
    return settings.speaker_profiles_dir / PROFILES_FILENAME


def _load_all_profiles() -> list[SpeakerProfile]:
    path = _profiles_file_path()
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [SpeakerProfile(**item) for item in raw]


def _save_all_profiles(profiles: list[SpeakerProfile]) -> None:
    path = _profiles_file_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [p.model_dump(mode="json") for p in profiles]
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def to_public_profile(profile: SpeakerProfile) -> SpeakerProfilePublic:
    return SpeakerProfilePublic(
        profile_id=profile.profile_id,
        name=profile.name,
        is_default_primary=profile.is_default_primary,
        embedding_dim=len(profile.embedding),
        speech_duration_seconds=profile.speech_duration_seconds,
        total_duration_seconds=profile.total_duration_seconds,
        enrollment_warning=profile.enrollment_warning,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def list_profiles() -> SpeakerProfileListResponse:
    profiles = _load_all_profiles()
    default_id = next((p.profile_id for p in profiles if p.is_default_primary), None)
    return SpeakerProfileListResponse(
        profiles=[to_public_profile(p) for p in profiles],
        default_profile_id=default_id,
    )


def get_all_profiles_internal() -> list[SpeakerProfile]:
    return _load_all_profiles()


def get_default_primary_profile() -> Optional[SpeakerProfile]:
    profiles = _load_all_profiles()
    return next((p for p in profiles if p.is_default_primary), None)


async def enroll_speaker_profile(
    name: str,
    file: UploadFile,
    set_as_default: bool = False,
) -> SpeakerProfilePublic:
    clean_name = name.strip()
    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Speaker profile name cannot be empty.",
        )

    filename = file.filename or ""
    ext = Path(filename).suffix.lower()
    if ext not in settings.supported_audio_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{ext}'. Supported: {sorted(settings.supported_audio_extensions)}",
        )

    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = settings.temp_dir / f"enroll_{uuid.uuid4().hex}{ext}"

    try:
        content = await file.read()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded enrollment file is empty.",
            )
        if len(content) > MAX_ENROLLMENT_FILE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Enrollment file exceeds 200 MB limit.",
            )
        temp_path.write_bytes(content)

        try:
            audio, sr, total_duration = load_and_prepare_audio(temp_path)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid or unreadable audio file: {exc}",
            ) from exc

        speech_segments = detect_speech_segments(audio, sample_rate=sr)
        speech_duration = round(
            sum(max(0.0, seg["end"] - seg["start"]) for seg in speech_segments), 2
        )

        if speech_duration < MIN_ENROLLMENT_SPEECH_SECONDS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient speech detected ({speech_duration:.1f}s). "
                    f"At least {MIN_ENROLLMENT_SPEECH_SECONDS:.0f}s of clear speech is required "
                    f"(30-60s recommended)."
                ),
            )

        warning = None
        if speech_duration < RECOMMENDED_ENROLLMENT_SPEECH_SECONDS:
            warning = (
                f"Detected {speech_duration:.1f}s of speech. "
                f"For best accuracy, 30-60s of clean speech is recommended."
            )

        model_manager.ensure_embedding_ready()
        embedding = model_manager.embedding.extract_embedding(audio, sample_rate=sr)
        if not embedding:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to extract speaker embedding.",
            )

        profiles = _load_all_profiles()
        make_default = set_as_default or len(profiles) == 0
        if make_default:
            for p in profiles:
                p.is_default_primary = False

        now = datetime.now(timezone.utc)
        profile = SpeakerProfile(
            profile_id=uuid.uuid4().hex[:12],
            name=clean_name,
            is_default_primary=make_default,
            embedding=embedding,
            speech_duration_seconds=speech_duration,
            total_duration_seconds=round(total_duration, 2),
            enrollment_warning=warning,
            created_at=now,
            updated_at=now,
        )
        profiles.append(profile)
        _save_all_profiles(profiles)
        return to_public_profile(profile)
    finally:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)


def update_profile(profile_id: str, update: SpeakerProfileUpdate) -> SpeakerProfilePublic:
    profiles = _load_all_profiles()
    target = next((p for p in profiles if p.profile_id == profile_id), None)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Speaker profile not found.",
        )

    if update.name is not None:
        clean_name = update.name.strip()
        if not clean_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Speaker profile name cannot be empty.",
            )
        target.name = clean_name

    if update.is_default_primary is True:
        for p in profiles:
            p.is_default_primary = p.profile_id == profile_id
    elif update.is_default_primary is False:
        target.is_default_primary = False

    target.updated_at = datetime.now(timezone.utc)
    _save_all_profiles(profiles)
    return to_public_profile(target)


def delete_profile(profile_id: str) -> dict:
    profiles = _load_all_profiles()
    remaining = [p for p in profiles if p.profile_id != profile_id]
    if len(remaining) == len(profiles):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Speaker profile not found.",
        )
    _save_all_profiles(remaining)
    return {"deleted": True, "profile_id": profile_id}
