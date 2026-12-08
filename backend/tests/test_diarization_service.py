from unittest.mock import patch

import numpy as np

from app.services.diarization_service import diarize_audio


def test_reconciles_speaker_ids_and_deduplicates_shared_boundary_turns():
    chunks = [
        (np.zeros(8, dtype=np.float32), 0.0),
        (np.zeros(8, dtype=np.float32), 4.0),
    ]
    diarization_results = [
        [{"start": 4.0, "end": 8.0, "speaker_id": "SPEAKER_00"}],
        [
            {"start": 0.0, "end": 4.0, "speaker_id": "LOCAL_A"},
            {"start": 4.0, "end": 6.0, "speaker_id": "LOCAL_B"},
        ],
    ]

    with patch("app.services.diarization_service.iter_audio_chunks", return_value=iter(chunks)), \
         patch("app.services.diarization_service.model_manager.ensure_diarization_ready"), \
         patch(
             "app.services.diarization_service.model_manager.diarization.diarize",
             side_effect=diarization_results,
         ):
        turns = diarize_audio(np.zeros(12, dtype=np.float32), sample_rate=1)

    assert turns == [
        {"start": 4.0, "end": 8.0, "speaker_id": "SPEAKER_00"},
        {"start": 8.0, "end": 10.0, "speaker_id": "CHUNK_1_LOCAL_B"},
    ]


def test_does_not_merge_speakers_without_sufficient_overlap_evidence():
    chunks = [
        (np.zeros(8, dtype=np.float32), 0.0),
        (np.zeros(8, dtype=np.float32), 4.0),
    ]
    diarization_results = [
        [{"start": 0.0, "end": 2.0, "speaker_id": "SPEAKER_00"}],
        [{"start": 0.0, "end": 2.0, "speaker_id": "SPEAKER_00"}],
    ]

    with patch("app.services.diarization_service.iter_audio_chunks", return_value=iter(chunks)), \
         patch("app.services.diarization_service.model_manager.ensure_diarization_ready"), \
         patch(
             "app.services.diarization_service.model_manager.diarization.diarize",
             side_effect=diarization_results,
         ):
        turns = diarize_audio(np.zeros(12, dtype=np.float32), sample_rate=1)

    assert turns == [
        {"start": 0.0, "end": 2.0, "speaker_id": "SPEAKER_00"},
        {"start": 4.0, "end": 6.0, "speaker_id": "CHUNK_1_SPEAKER_00"},
    ]
