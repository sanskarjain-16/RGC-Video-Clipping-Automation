import asyncio
import time
from pathlib import Path
from unittest.mock import patch

import httpx
import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.interval_service import generate_background_intervals
from app.services.overlap_detection_service import detect_overlaps
from app.services.speaker_scoring_service import estimate_dominant_speaker
from app.services.vad_service import detect_speech_segments


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    yield


def test_models_status_endpoint():
    client = TestClient(app)
    res = client.get("/api/v1/models/status")
    assert res.status_code == 200
    data = res.json()
    assert data["device"] in ("cpu", "cuda")
    assert "vad" in data["models"]
    assert "diarization" in data["models"]


def test_dominant_speaker_and_uncertainty():
    # Clear dominant speaker
    turns = [
        {"start": 0.0, "end": 5.0, "speaker_id": "SPEAKER_00"},
        {"start": 6.0, "end": 7.0, "speaker_id": "SPEAKER_01"},
    ]
    dom, speakers = estimate_dominant_speaker(turns)
    assert dom.speaker_id == "SPEAKER_00"
    assert dom.is_uncertain is False
    assert len(speakers) == 2

    # Ambiguous (similar duration)
    ambiguous_turns = [
        {"start": 0.0, "end": 5.0, "speaker_id": "SPEAKER_00"},
        {"start": 5.5, "end": 10.2, "speaker_id": "SPEAKER_01"},
    ]
    dom2, _ = estimate_dominant_speaker(ambiguous_turns)
    assert dom2.is_uncertain is True


def test_overlap_detection_and_interval_generation():
    turns = [
        {"start": 0.0, "end": 10.0, "speaker_id": "SPEAKER_00"},
        {"start": 3.0, "end": 4.5, "speaker_id": "SPEAKER_01"},
        {"start": 12.0, "end": 13.0, "speaker_id": "SPEAKER_01"},
    ]
    dom, _ = estimate_dominant_speaker(turns)
    annotated = detect_overlaps(turns, dom.speaker_id)
    intervals = generate_background_intervals(annotated, dom, media_duration=15.0)

    assert len(intervals) == 2
    assert intervals[0].is_overlap is True
    assert intervals[0].reason == "overlapping_speech"
    assert intervals[0].confidence == "high"
    assert intervals[1].is_overlap is False
    assert all(0.0 <= iv.start < iv.end <= 15.0 for iv in intervals)


def test_real_silero_vad_on_silence_and_noise():
    sr = 16000
    silence = np.zeros(sr * 2, dtype=np.float32)
    t0 = time.perf_counter()
    segs_silence = detect_speech_segments(silence, sample_rate=sr)
    elapsed = time.perf_counter() - t0
    assert segs_silence == []
    assert elapsed < 10.0

    # White noise (fan/traffic-like) should not trigger speech
    rng = np.random.default_rng(42)
    noise = (rng.normal(0, 0.02, sr * 2)).astype(np.float32)
    segs_noise = detect_speech_segments(noise, sample_rate=sr)
    assert len(segs_noise) == 0


@pytest.mark.anyio
async def test_analyze_endpoint_with_mocked_diarization(tmp_path: Path):
    wav_path = tmp_path / "test.wav"
    sf.write(str(wav_path), np.zeros(16000 * 3, dtype=np.float32), 16000)

    mock_turns = [
        {"start": 0.0, "end": 2.5, "speaker_id": "SPEAKER_00"},
        {"start": 1.0, "end": 1.8, "speaker_id": "SPEAKER_01"},
    ]

    with patch("app.services.detection_service.detect_speech_segments", return_value=[{"start": 0.0, "end": 2.5}]), \
         patch("app.services.detection_service.diarize_audio", return_value=mock_turns):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as ac:
            with wav_path.open("rb") as f:
                up = await ac.post("/api/v1/files/upload", files={"file": ("test.wav", f, "audio/wav")})
            assert up.status_code == 201
            file_id = up.json()["file_id"]

            an = await ac.post(f"/api/v1/files/{file_id}/analyze")
            assert an.status_code == 200
            job_id = an.json()["job_id"]

            for _ in range(30):
                jr = await ac.get(f"/api/v1/jobs/{job_id}")
                if jr.json()["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.05)

            assert jr.json()["status"] == "completed"
            res = await ac.get(f"/api/v1/files/{file_id}/analysis")
            assert res.status_code == 200
            data = res.json()
            assert data["speaker_count"] == 2
            assert data["overlap_count"] == 1


@pytest.mark.anyio
async def test_real_pyannote_and_vad_api_integration(tmp_path: Path):
    """Real end-to-end API test using actual Silero VAD + pyannote.audio on CPU."""
    wav_path = tmp_path / "real_silence.wav"
    sf.write(str(wav_path), np.zeros(16000 * 2, dtype=np.float32), 16000)

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as ac:
        with wav_path.open("rb") as f:
            up = await ac.post("/api/v1/files/upload", files={"file": ("real_silence.wav", f, "audio/wav")})
        assert up.status_code == 201
        file_id = up.json()["file_id"]

        an = await ac.post(f"/api/v1/files/{file_id}/analyze")
        assert an.status_code == 200
        job_id = an.json()["job_id"]

        for _ in range(120):
            jr = await ac.get(f"/api/v1/jobs/{job_id}")
            if jr.json()["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.2)

        assert jr.json()["status"] == "completed"
        res = await ac.get(f"/api/v1/files/{file_id}/analysis")
        assert res.status_code == 200
        data = res.json()
        assert data["speaker_count"] == 0
        assert data["background_count"] == 0
