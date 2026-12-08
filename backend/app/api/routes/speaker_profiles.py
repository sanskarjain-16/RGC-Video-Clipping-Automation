from fastapi import APIRouter, File, Form, UploadFile

from app.schemas.speaker_profile import (
    SpeakerProfileListResponse,
    SpeakerProfilePublic,
    SpeakerProfileUpdate,
)
from app.services.speaker_profile_service import (
    delete_profile,
    enroll_speaker_profile,
    list_profiles,
    update_profile,
)

router = APIRouter(prefix="/speaker-profiles", tags=["speaker-profiles"])


@router.get("", response_model=SpeakerProfileListResponse)
def get_speaker_profiles():
    return list_profiles()


@router.post("/enroll", response_model=SpeakerProfilePublic)
async def enroll_speaker(
    name: str = Form(...),
    set_as_default: bool = Form(False),
    file: UploadFile = File(...),
):
    return await enroll_speaker_profile(
        name=name, file=file, set_as_default=set_as_default
    )


@router.patch("/{profile_id}", response_model=SpeakerProfilePublic)
def patch_speaker_profile(profile_id: str, payload: SpeakerProfileUpdate):
    return update_profile(profile_id, payload)


@router.delete("/{profile_id}")
def remove_speaker_profile(profile_id: str):
    return delete_profile(profile_id)
