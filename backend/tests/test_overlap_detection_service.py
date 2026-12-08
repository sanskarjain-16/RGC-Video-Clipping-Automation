from app.services.overlap_detection_service import detect_overlaps


def test_unknown_primary_fails_closed_without_cut_candidates():
    turns = [
        {"start": 1.0, "end": 2.0, "speaker_id": "SPEAKER_00"},
        {"start": 2.1, "end": 3.0, "speaker_id": "SPEAKER_01"},
    ]

    assert detect_overlaps(turns, None) == []


def test_non_primary_turn_is_candidate_when_primary_is_known():
    turns = [
        {"start": 1.0, "end": 3.0, "speaker_id": "PRIMARY"},
        {"start": 4.0, "end": 5.0, "speaker_id": "OTHER"},
    ]

    result = detect_overlaps(turns, "PRIMARY")

    assert len(result) == 1
    assert result[0]["speaker_id"] == "OTHER"
    assert result[0]["is_overlap"] is False
    assert result[0]["reason"] == "non_dominant_speaker"


def test_overlapping_non_primary_turn_is_flagged_for_manual_review():
    turns = [
        {"start": 1.0, "end": 3.0, "speaker_id": "PRIMARY"},
        {"start": 2.0, "end": 4.0, "speaker_id": "OTHER"},
    ]

    result = detect_overlaps(turns, "PRIMARY")

    assert len(result) == 1
    assert result[0]["is_overlap"] is True
    assert result[0]["reason"] == "overlapping_speech"
