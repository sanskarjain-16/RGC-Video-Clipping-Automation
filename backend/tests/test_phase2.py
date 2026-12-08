import asyncio
import hashlib
import subprocess
import time
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.ffmpeg_service import FFmpegExecutionError


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    yield


@pytest.fixture
def client():
    return TestClient(app)


def _create_sample_wav(path: Path) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-acodec", "pcm_s16le", str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


def _create_sample_mp3(path: Path) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-acodec", "libmp3lame", str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


def _create_sample_mp4(path: Path) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=320x240:d=1",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-c:v", "libx264", "-c:a", "aac", "-shortest", str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


def test_wav_upload_and_skip_extraction(client: TestClient, tmp_path: Path):
    wav_path = _create_sample_wav(tmp_path / "sample.wav")
    with wav_path.open("rb") as f:
        res = client.post("/api/v1/files/upload", files={"file": ("sample.wav", f, "audio/wav")})
    assert res.status_code == 201
    data = res.json()
    assert data["media_type"] == "audio"
    assert data["audio_extraction_status"] == "ready"
    assert data["duration"] is not None

    # Audio upload should skip unnecessary extraction
    ext_res = client.post(f"/api/v1/files/{data['file_id']}/extract-audio")
    assert ext_res.status_code == 200
    job = ext_res.json()
    assert job["status"] == "completed"
    assert job["progress"] == 100


def test_mp3_upload(client: TestClient, tmp_path: Path):
    mp3_path = _create_sample_mp3(tmp_path / "sample.mp3")
    with mp3_path.open("rb") as f:
        res = client.post("/api/v1/files/upload", files={"file": ("sample.mp3", f, "audio/mpeg")})
    assert res.status_code == 201
    data = res.json()
    assert data["media_type"] == "audio"
    assert data["audio_codec"] == "mp3"


@pytest.mark.anyio
async def test_video_upload_extraction_and_original_unchanged(tmp_path: Path):
    mp4_path = _create_sample_mp4(tmp_path / "sample.mp4")
    original_hash = hashlib.sha256(mp4_path.read_bytes()).hexdigest()

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as ac:
        with mp4_path.open("rb") as f:
            res = await ac.post("/api/v1/files/upload", files={"file": ("sample.mp4", f, "video/mp4")})
        assert res.status_code == 201
        data = res.json()
        file_id = data["file_id"]
        assert data["media_type"] == "video"
        assert data["resolution"] == "320x240"
        assert data["audio_extraction_status"] == "pending"

        ext_res = await ac.post(f"/api/v1/files/{file_id}/extract-audio")
        assert ext_res.status_code == 200
        job_id = ext_res.json()["job_id"]

        for _ in range(50):
            job_res = await ac.get(f"/api/v1/jobs/{job_id}")
            assert job_res.status_code == 200
            job_data = job_res.json()
            if job_data["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.1)

    assert job_data["status"] == "completed"
    extracted_wav = settings.extracted_audio_dir / file_id / "extracted_audio.wav"
    assert extracted_wav.exists() and extracted_wav.stat().st_size > 0

    # Verify original file is untouched
    stored_original = settings.uploads_dir / file_id / "sample.mp4"
    assert hashlib.sha256(stored_original.read_bytes()).hexdigest() == original_hash


def test_reject_unsupported_format(client: TestClient):
    res = client.post("/api/v1/files/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert res.status_code == 400


def test_reject_empty_file(client: TestClient):
    res = client.post("/api/v1/files/upload", files={"file": ("empty.wav", b"", "audio/wav")})
    assert res.status_code == 400


def test_reject_oversized_file(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_size_bytes", 10)
    res = client.post("/api/v1/files/upload", files={"file": ("big.wav", b"0" * 50, "audio/wav")})
    assert res.status_code == 413


def test_reject_corrupt_media(client: TestClient):
    res = client.post("/api/v1/files/upload", files={"file": ("bad.wav", b"not-a-wav-file", "audio/wav")})
    assert res.status_code == 400


def test_list_and_delete_project(client: TestClient, tmp_path: Path):
    wav_path = _create_sample_wav(tmp_path / "sample.wav")
    with wav_path.open("rb") as f:
        up_res = client.post("/api/v1/files/upload", files={"file": ("sample.wav", f, "audio/wav")})
    file_id = up_res.json()["file_id"]

    list_res = client.get("/api/v1/files")
    assert list_res.status_code == 200
    assert any(item["file_id"] == file_id for item in list_res.json()["files"])

    del_res = client.delete(f"/api/v1/files/{file_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    get_res = client.get(f"/api/v1/files/{file_id}")
    assert get_res.status_code == 404


def test_invalid_project_id(client: TestClient):
    res = client.get("/api/v1/files/../../etc/passwd")
    assert res.status_code in (400, 404)
    res2 = client.get("/api/v1/files/not-a-uuid")
    assert res2.status_code == 400


def test_ffmpeg_failure_handling(client: TestClient, tmp_path: Path):
    mp4_path = _create_sample_mp4(tmp_path / "sample.mp4")
    with mp4_path.open("rb") as f:
        up_res = client.post("/api/v1/files/upload", files={"file": ("sample.mp4", f, "video/mp4")})
    file_id = up_res.json()["file_id"]

    with patch("app.services.job_service.extract_audio_to_wav", side_effect=FFmpegExecutionError("Mock FFmpeg error")):
        ext_res = client.post(f"/api/v1/files/{file_id}/extract-audio")
        job_id = ext_res.json()["job_id"]
        for _ in range(10):
            job_res = client.get(f"/api/v1/jobs/{job_id}")
            if job_res.json()["status"] == "failed":
                break
            time.sleep(0.1)
        assert job_res.json()["status"] == "failed"
        assert "Mock FFmpeg error" in job_res.json()["error"]
