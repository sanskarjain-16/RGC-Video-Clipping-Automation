from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.speaker_profile import SpeakerIdentificationResult


class DetectionInterval(BaseModel):
    id: str
    start: float
    end: float
    speaker_id: str
    classification: Literal["dominant", "background"] = "background"
    is_overlap: bool = False
    confidence: Literal["high", "medium", "low"] = "medium"
    status: Literal["pending", "approved", "rejected"] = "pending"
    reason: str
    raw_score: Optional[float] = None


class SpeakerSummary(BaseModel):
    speaker_id: str
    total_duration: float
    turn_count: int
    is_dominant: bool = False
    identification_status: Optional[str] = None
    matched_profile_id: Optional[str] = None
    matched_profile_name: Optional[str] = None
    similarity_score: Optional[float] = None


class DominantSpeakerInfo(BaseModel):
    speaker_id: Optional[str] = None
    is_uncertain: bool = False
    reason: str


class AnalysisResult(BaseModel):
    file_id: str
    duration: float
    speaker_count: int
    dominant_speaker: DominantSpeakerInfo
    speakers: list[SpeakerSummary]
    intervals: list[DetectionInterval]
    background_count: int
    overlap_count: int
    processing_time_seconds: float
    analyzed_at: datetime
    speaker_identifications: list[SpeakerIdentificationResult] = Field(default_factory=list)
    identified_primary_speaker: Optional[SpeakerIdentificationResult] = None


class ModelStatusResponse(BaseModel):
    device: str
    models: dict
