from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    yield


def test_waveform_generation_caching_and_audio_stream(tmp_path: Path):
    client = TestClient(app)
    sr = 16000
    t = np.linspace(0, 2.0, sr * 2, endpoint=False, dtype=np.float32)
    audio = 0.5 * np.sin(2 * np.pi * 440 * t)
    wav_path = tmp_path / "tone.wav"
    sf.write(str(wav_path), audio, sr)

    with wav_path.open("rb") as f:
        up = client.post("/api/v1/files/upload", files={"file": ("tone.wav", f, "audio/wav")})
    assert up.status_code == 201
    file_id = up.json()["file_id"]

    wf1 = client.get(f"/api/v1/files/{file_id}/waveform?peaks=200")
    assert wf1.status_code == 200
    data = wf1.json()
    assert data["file_id"] == file_id
    assert len(data["peaks"]) == 200
    assert max(data["peaks"]) > 0.4

    # Cached file should exist
    cache_file = settings.temp_dir / file_id / "waveform_200.json"
    assert cache_file.exists()

    # Audio stream endpoint
    audio_res = client.get(f"/api/v1/files/{file_id}/audio")
    assert audio_res.status_code == 200
    assert len(audio_res.content) > 0


def test_waveform_invalid_file_id():
    client = TestClient(app)
    res = client.get("/api/v1/files/not-a-uuid/waveform")
    assert res.status_code == 400
    res2 = client.get("/api/v1/files/00000000-0000-0000-0000-000000000000/waveform")
    assert res2.status_code == 404
