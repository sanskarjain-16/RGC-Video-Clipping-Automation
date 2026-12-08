import json
import time
from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException, status

from app.core.config import settings
from app.schemas.analysis import AnalysisResult
from app.services.audio_preprocessing_service import load_and_prepare_audio
from app.services.diarization_service import diarize_audio
from app.services.interval_service import generate_background_intervals
from app.services.media_service import get_original_file_path, load_metadata
from app.services.overlap_detection_service import detect_overlaps
from app.services.speaker_identification_service import identify_speakers
from app.services.speaker_scoring_service import estimate_dominant_speaker
from app.services.vad_service import detect_speech_segments
from app.utils.file_utils import safe_resolve_child, validate_project_id

ANALYSIS_FILENAME = "analysis.json"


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


def run_analysis_pipeline(file_id: str) -> AnalysisResult:
    start_time = time.perf_counter()
    audio_path = _resolve_audio_source(file_id)
    audio, sr, duration = load_and_prepare_audio(audio_path)

    # Step 2: VAD
    speech_segments = detect_speech_segments(audio, sample_rate=sr)

    # Step 3: Speaker diarization (only if speech is detected)
    turns = diarize_audio(audio, sample_rate=sr) if speech_segments else []

    # Step 4: Dominant speaker estimation
    dominant_info, speakers = estimate_dominant_speaker(turns)

    # Step 4b: Primary speaker identification against enrolled profiles (evidence only)
    identifications = identify_speakers(audio, sr, turns) if turns else []
    id_by_speaker = {item.speaker_id: item for item in identifications}
    for spk in speakers:
        match = id_by_speaker.get(spk.speaker_id)
        if match:
            spk.identification_status = match.status
            spk.matched_profile_id = match.matched_profile_id
            spk.matched_profile_name = match.matched_profile_name
            spk.similarity_score = match.similarity_score

    identified_primary = next(
        (
            item
            for item in identifications
            if item.status in ("Confirmed Primary Speaker", "Likely Primary Speaker")
        ),
        None,
    )

    # Step 5 & 6: Background & overlapping speech
    annotated_turns = detect_overlaps(turns, dominant_info.speaker_id)

    # Step 7: Interval generation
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
        overlap_count=sum(1 for iv in intervals if iv.is_overlap),
        processing_time_seconds=elapsed,
        analyzed_at=datetime.now(timezone.utc),
        speaker_identifications=identifications,
        identified_primary_speaker=identified_primary,
    )
    save_analysis(result)
    return result
