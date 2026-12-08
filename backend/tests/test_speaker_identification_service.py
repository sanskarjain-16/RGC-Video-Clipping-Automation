from app.schemas.speaker_profile import SpeakerMatchCandidate
from app.services.speaker_identification_service import classify_speaker_match


def candidate(profile_id, name, similarity, is_primary):
    return SpeakerMatchCandidate(
        profile_id=profile_id,
        profile_name=name,
        similarity=similarity,
        is_default_primary=is_primary,
    )


def test_strong_default_primary_match_is_confirmed():
    result = classify_speaker_match(
        "SPEAKER_00",
        8.0,
        [candidate("primary-id", "Presenter", 0.82, True)],
    )

    assert result.status == "Confirmed Primary Speaker"
    assert result.matched_profile_id == "primary-id"


def test_weak_default_primary_match_is_not_confirmed():
    result = classify_speaker_match(
        "SPEAKER_00",
        8.0,
        [candidate("primary-id", "Presenter", 0.50, True)],
    )

    assert result.status == "Uncertain Identification"


def test_ambiguous_profile_match_is_uncertain():
    result = classify_speaker_match(
        "SPEAKER_00",
        8.0,
        [
            candidate("primary-id", "Presenter", 0.78, True),
            candidate("other-id", "Teammate", 0.75, False),
        ],
    )

    assert result.status == "Uncertain Identification"
