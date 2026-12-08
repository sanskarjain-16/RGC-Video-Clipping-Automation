from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field


IdentificationStatus = Literal[
    "Confirmed Primary Speaker",
    "Likely Primary Speaker",
    "Non-Primary Speaker",
    "Unknown Speaker",
    "Uncertain Identification",
]


class SpeakerProfile(BaseModel):
    profile_id: str
    name: str
    is_default_primary: bool = False
    embedding: list[float]
    speech_duration_seconds: float
    total_duration_seconds: float
    enrollment_warning: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class SpeakerProfilePublic(BaseModel):
    profile_id: str
    name: str
    is_default_primary: bool = False
    embedding_dim: int
    speech_duration_seconds: float
    total_duration_seconds: float
    enrollment_warning: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class SpeakerProfileListResponse(BaseModel):
    profiles: list[SpeakerProfilePublic]
    default_profile_id: Optional[str] = None


class SpeakerProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    is_default_primary: Optional[bool] = None


class SpeakerMatchCandidate(BaseModel):
    profile_id: str
    profile_name: str
    similarity: float
    is_default_primary: bool = False


class SpeakerIdentificationResult(BaseModel):
    speaker_id: str
    status: IdentificationStatus
    matched_profile_id: Optional[str] = None
    matched_profile_name: Optional[str] = None
    similarity_score: Optional[float] = None
    margin_over_second: Optional[float] = None
    evaluated_duration_seconds: float = 0.0
    reason: str
    candidates: list[SpeakerMatchCandidate] = Field(default_factory=list)
