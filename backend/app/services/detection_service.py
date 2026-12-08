import json
import time
from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.analysis import AnalysisResult, DominantSpeakerInfo
from app.services.audio_preprocessing_service import load_and_prepare_audio
from app.services.diarization_service import diarize_audio
from app.services.interval_service import generate_background_intervals
from app.services.media_service import get_original_file_path, load_metadata
from app.services.overlap_detection_service import detect_overlaps
from app.services.speaker_identification_service import identify_speakers
from app.services.speaker_profile_service import get_default_primary_profile
from app.services.speaker_scoring_service import estimate_dominant_speaker
from app.services.vad_service import detect_speech_segments
from app.utils.file_utils import safe_resolve_child, validate_project_id

ANALYSIS_FILENAME = "analysis.json"
CONFIDENT_PRIMARY_STATUSES = ("Confirmed Primary Speaker", "Likely Primary Speaker")


def _analysis_path(file_id: str) -> Path:
    validate_project_id(file_id)
    return safe_resolve_child(settings.uploads_dir, file_id, ANALYSIS_FILENAME)


def save_analysis(result: AnalysisResult) -> None:
    path = _analysis_path(result.file_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(result.model_dump_json(indent=2), encoding="utf-8")


def load_analysis(file_id: str) -> AnalysisResult:
    path = _analysis_path(file_id)
    if not path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis results not found for this project.",
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    return AnalysisResult(**data)


def _resolve_audio_source(file_id: str) -> Path:
    meta = load_metadata(file_id)
    if meta.media_type == "audio":
        return get_original_file_path(file_id)
    extracted = safe_resolve_child(
        settings.extracted_audio_dir, file_id, "extracted_audio.wav"
    )
    if not extracted.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Extracted audio not found. Please run audio extraction first.",
        )
    return extracted


def _apply_registered_primary(
    dominant_info: DominantSpeakerInfo,
    speakers: list,
    identifications: list,
    primary_profile,
) -> tuple[DominantSpeakerInfo, object]:
    """Prefer the enrolled default voice; fail closed if it is not confidently found."""
    if primary_profile is None:
        return dominant_info, None

    match = next(
        (
            item
            for item in identifications
            if item.matched_profile_id == primary_profile.profile_id
            and item.status in CONFIDENT_PRIMARY_STATUSES
        ),
        None,
    )
    if match is None:
        for speaker in speakers:
            speaker.is_dominant = False
        return (
            DominantSpeakerInfo(
                speaker_id=None,
                is_uncertain=True,
                reason=(
                    f"Registered primary speaker '{primary_profile.name}' could not "
                    "be identified confidently. No automatic background cuts were generated."
                ),
            ),
            None,
        )

    for speaker in speakers:
        speaker.is_dominant = speaker.speaker_id == match.speaker_id

    return (
        DominantSpeakerInfo(
            speaker_id=match.speaker_id,
            is_uncertain=False,
            reason=f"Primary speaker verified against registered voice profile '{primary_profile.name}'.",
        ),
        match,
    )


def run_analysis_pipeline(file_id: str) -> AnalysisResult:
    start_time = time.perf_counter()
    audio_path = _resolve_audio_source(file_id)
    audio, sr, duration = load_and_prepare_audio(audio_path)

    # Step 2: Voice activity detection
    speech_segments = detect_speech_segments(audio, sample_rate=sr)

    # Step 3: Speaker diarization (only if speech is detected)
    turns = diarize_audio(audio, sample_rate=sr) if speech_segments else []

    # Step 4: Duration-based dominant speaker is a fallback when no default
    # voice profile has been enrolled.
    dominant_info, speakers = estimate_dominant_speaker(turns)

    # Step 4b: Compare diarized speakers with enrolled voice profiles.
    identifications = identify_speakers(audio, sr, turns) if turns else []
    id_by_speaker = {item.speaker_id: item for item in identifications}
    for speaker in speakers:
        match = id_by_speaker.get(speaker.speaker_id)
        if match:
            speaker.identification_status = match.status
            speaker.matched_profile_id = match.matched_profile_id
            speaker.matched_profile_name = match.matched_profile_name
            speaker.similarity_score = match.similarity_score

    primary_profile = get_default_primary_profile()
    identified_primary = None
    if primary_profile is not None:
        dominant_info, identified_primary = _apply_registered_primary(
            dominant_info, speakers, identifications, primary_profile
        )

    # Step 5 & 6: Only generate background candidates after a primary speaker
    # has been established. Unknown primary identity means no automatic cuts.
    annotated_turns = detect_overlaps(turns, dominant_info.speaker_id)

    # Step 7: Generate padded, merged, and duration-clamped review intervals.
    intervals = generate_background_intervals(
        annotated_turns, dominant_info, media_duration=duration
    )

    elapsed = round(time.perf_counter() - start_time, 3)
    result = AnalysisResult(
        file_id=file_id,
        duration=duration,
        speaker_count=len(speakers),
        dominant_speaker=dominant_info,
        speakers=speakers,
        intervals=intervals,
        background_count=len(intervals),
        overlap_count=sum(1 for interval in intervals if interval.is_overlap),
        processing_time_seconds=elapsed,
        analyzed_at=datetime.now(timezone.utc),
        speaker_identifications=identifications,
        identified_primary_speaker=identified_primary,
    )
    save_analysis(result)
    return result
