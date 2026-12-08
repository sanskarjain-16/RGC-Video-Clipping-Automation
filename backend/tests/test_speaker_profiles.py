from unittest.mock import patch
import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient

from app.ai.adapters.embedding_adapter import EmbeddingAdapter
from app.core.config import settings
from app.main import app
from app.schemas.speaker_profile import SpeakerMatchCandidate
from app.services.speaker_identification_service import (
    classify_speaker_match,
    cosine_similarity,
    identify_speakers,
)
from app.services.speaker_profile_service import list_profiles

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_profiles_dir(tmp_path, monkeypatch):
    profiles_dir = tmp_path / "speaker_profiles"
    temp_dir = tmp_path / "temp"
    profiles_dir.mkdir(parents=True, exist_ok=True)
    temp_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    yield


def _mock_embedding_unit(vec_seed: list[float]) -> list[float]:
    arr = np.asarray(vec_seed, dtype=np.float32)
    arr = arr / np.linalg.norm(arr)
    return arr.tolist()


def test_enroll_speaker_success():
    with (
        patch("app.services.speaker_profile_service.load_and_prepare_audio") as mock_load,
        patch("app.services.speaker_profile_service.detect_speech_segments") as mock_vad,
        patch("app.services.speaker_profile_service.model_manager") as mock_mm,
    ):
        mock_load.return_value = (torch.zeros(16000 * 35), 16000, 35.0)
        mock_vad.return_value = [{"start": 0.0, "end": 35.0}]
        mock_mm.embedding.extract_embedding.return_value = _mock_embedding_unit([1.0, 0.0, 0.0])

        res = client.post(
            "/api/v1/speaker-profiles/enroll",
            data={"name": "Sir - Primary Speaker", "set_as_default": "true"},
            files={"file": ("sir.wav", b"RIFFfakewavdata", "audio/wav")},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["name"] == "Sir - Primary Speaker"
        assert body["is_default_primary"] is True
        assert body["speech_duration_seconds"] == 35.0
        assert body["embedding_dim"] == 3


def test_enroll_invalid_audio_format():
    res = client.post(
        "/api/v1/speaker-profiles/enroll",
        data={"name": "Sir"},
        files={"file": ("notes.txt", b"not audio", "text/plain")},
    )
    assert res.status_code == 400
    assert "Unsupported audio format" in res.json()["detail"]


def test_enroll_insufficient_speech_duration():
    with (
        patch("app.services.speaker_profile_service.load_and_prepare_audio") as mock_load,
        patch("app.services.speaker_profile_service.detect_speech_segments") as mock_vad,
    ):
        mock_load.return_value = (torch.zeros(16000 * 5), 16000, 5.0)
        mock_vad.return_value = [{"start": 0.0, "end": 4.0}]

        res = client.post(
            "/api/v1/speaker-profiles/enroll",
            data={"name": "Short Clip"},
            files={"file": ("short.wav", b"RIFFfake", "audio/wav")},
        )
        assert res.status_code == 400
        assert "Insufficient speech detected" in res.json()["detail"]


def test_embedding_extraction_l2_normalized():
    adapter = EmbeddingAdapter()
    adapter._inference = lambda inp: np.array([[3.0, 4.0]], dtype=np.float32)
    emb = adapter.extract_embedding(torch.zeros(16000), sample_rate=16000)
    assert len(emb) == 2
    assert pytest.approx(np.linalg.norm(emb), abs=1e-5) == 1.0


def test_cosine_similarity_calculation():
    assert pytest.approx(cosine_similarity([1.0, 0.0], [1.0, 0.0]), abs=1e-5) == 1.0
    assert pytest.approx(cosine_similarity([1.0, 0.0], [0.0, 1.0]), abs=1e-5) == 0.0
    assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0


def test_classify_confirmed_and_likely_primary_speaker():
    cands_confirmed = [
        SpeakerMatchCandidate(
            profile_id="p1", profile_name="Sir", similarity=0.85, is_default_primary=True
        ),
        SpeakerMatchCandidate(
            profile_id="p2", profile_name="Teammate", similarity=0.30, is_default_primary=False
        ),
    ]
    res1 = classify_speaker_match("SPEAKER_00", 15.0, cands_confirmed)
    assert res1.status == "Confirmed Primary Speaker"

    cands_likely = [
        SpeakerMatchCandidate(
            profile_id="p1", profile_name="Sir", similarity=0.62, is_default_primary=True
        ),
    ]
    res2 = classify_speaker_match("SPEAKER_00", 10.0, cands_likely)
    assert res2.status == "Likely Primary Speaker"


def test_classify_unknown_and_uncertain_speaker():
    cands_unknown = [
        SpeakerMatchCandidate(
            profile_id="p1", profile_name="Sir", similarity=0.25, is_default_primary=True
        )
    ]
    res_unk = classify_speaker_match("SPEAKER_01", 8.0, cands_unknown)
    assert res_unk.status == "Unknown Speaker"

    # Ambiguous margin between two profiles -> Uncertain Identification
    cands_ambiguous = [
        SpeakerMatchCandidate(
            profile_id="p1", profile_name="Sir", similarity=0.65, is_default_primary=True
        ),
        SpeakerMatchCandidate(
            profile_id="p2", profile_name="Teammate", similarity=0.62, is_default_primary=False
        ),
    ]
    res_unc = classify_speaker_match("SPEAKER_02", 8.0, cands_ambiguous)
    assert res_unc.status == "Uncertain Identification"

    # Short/noisy speech duration -> Uncertain Identification
    res_short = classify_speaker_match("SPEAKER_03", 1.2, cands_ambiguous)
    assert res_short.status == "Uncertain Identification"


def test_multiple_profiles_persistence_rename_and_delete():
    with (
        patch("app.services.speaker_profile_service.load_and_prepare_audio") as mock_load,
        patch("app.services.speaker_profile_service.detect_speech_segments") as mock_vad,
        patch("app.services.speaker_profile_service.model_manager") as mock_mm,
    ):
        mock_load.return_value = (torch.zeros(16000 * 30), 16000, 30.0)
        mock_vad.return_value = [{"start": 0.0, "end": 30.0}]
        mock_mm.embedding.extract_embedding.return_value = _mock_embedding_unit([1.0, 0.0, 0.0])

        r1 = client.post(
            "/api/v1/speaker-profiles/enroll",
            data={"name": "Sir", "set_as_default": "true"},
            files={"file": ("sir.wav", b"RIFF1", "audio/wav")},
        )
        p1_id = r1.json()["profile_id"]

        mock_mm.embedding.extract_embedding.return_value = _mock_embedding_unit([0.0, 1.0, 0.0])
        r2 = client.post(
            "/api/v1/speaker-profiles/enroll",
            data={"name": "Teammate A", "set_as_default": "false"},
            files={"file": ("tm.wav", b"RIFF2", "audio/wav")},
        )
        p2_id = r2.json()["profile_id"]

    # Persistence check
    listed = list_profiles()
    assert len(listed.profiles) == 2
    assert listed.default_profile_id == p1_id

    # Rename & switch default
    patch_res = client.patch(
        f"/api/v1/speaker-profiles/{p2_id}",
        json={"name": "Teammate Lead", "is_default_primary": True},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "Teammate Lead"
    assert patch_res.json()["is_default_primary"] is True

    # Delete
    del_res = client.delete(f"/api/v1/speaker-profiles/{p1_id}")
    assert del_res.status_code == 200
    assert len(list_profiles().profiles) == 1


def test_identify_speakers_noisy_or_empty_profiles():
    audio = torch.randn(16000 * 6)
    turns = [{"start": 0.0, "end": 5.0, "speaker_id": "SPEAKER_00"}]
    results = identify_speakers(audio, 16000, turns, profiles=[])
    assert len(results) == 1
    assert results[0].status == "Unknown Speaker"
