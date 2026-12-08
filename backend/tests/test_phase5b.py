import asyncio
import hashlib
import subprocess
from pathlib import Path
from unittest.mock import patch
import httpx
import pytest

from app.core.config import settings
from app.main import app


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    yield


def _make_wav(path: Path, dur: float = 4.0) -> Path:
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={dur}", "-acodec", "pcm_s16le", str(path)],
        check=True, capture_output=True,
    )
    return path


def _make_mp4(path: Path, dur: float = 4.0) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c=black:s=320x240:d={dur}",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={dur}",
            "-c:v", "libx264", "-c:a", "aac", "-shortest", str(path),
        ],
        check=True, capture_output=True,
    )
    return path


@pytest.mark.anyio
async def test_e2e_audio_workflow(tmp_path: Path):
    wav = _make_wav(tmp_path / "e2e.wav", 4.0)
    orig_hash = hashlib.sha256(wav.read_bytes()).hexdigest()

    # Keep the synthetic background turn separate from the primary speaker
    # so this workflow tests successful export without bypassing overlap safety.
    mock_turns = [
        {"start": 0.0, "end": 1.0, "speaker_id": "SPEAKER_00"},
        {"start": 1.0, "end": 2.0, "speaker_id": "SPEAKER_01"},
        {"start": 2.0, "end": 4.0, "speaker_id": "SPEAKER_00"},
    ]

    with patch("app.services.detection_service.detect_speech_segments", return_value=[{"start": 0.0, "end": 4.0}]), \
         patch("app.services.detection_service.diarize_audio", return_value=mock_turns):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
            with wav.open("rb") as f:
                up = await ac.post("/api/v1/files/upload", files={"file": ("e2e.wav", f, "audio/wav")})
            assert up.status_code == 201
            fid = up.json()["file_id"]

            an = await ac.post(f"/api/v1/files/{fid}/analyze")
            jid = an.json()["job_id"]
            for _ in range(30):
                jr = (await ac.get(f"/api/v1/jobs/{jid}")).json()
                if jr["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.05)
            assert jr["status"] == "completed"

            analysis = (await ac.get(f"/api/v1/files/{fid}/analysis")).json()
            iv_id = analysis["intervals"][0]["id"]

            # Approve the isolated background-speaker interval.
            review_response = await ac.put(
                f"/api/v1/files/{fid}/reviews/{iv_id}",
                json={"status": "approved_for_removal"},
            )
            assert review_response.status_code == 200
            plan = (await ac.post(f"/api/v1/files/{fid}/cut-plan/generate")).json()
            assert plan["validation_status"] == "valid"

            exp = (await ac.post(f"/api/v1/files/{fid}/export")).json()
            ejid = exp["job_id"]
            for _ in range(50):
                ejr = (await ac.get(f"/api/v1/files/{fid}/export/{ejid}")).json()
                if ejr["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.1)
            assert ejr["status"] == "completed"

            dl = await ac.get(f"/api/v1/files/{fid}/export/{ejid}/download")
            assert dl.status_code == 200
            assert len(dl.content) > 0

            # Original media stream & integrity
            orig_stream = await ac.get(f"/api/v1/files/{fid}/media")
            assert orig_stream.status_code == 200
            stored = settings.uploads_dir / fid / "e2e.wav"
            assert hashlib.sha256(stored.read_bytes()).hexdigest() == orig_hash


@pytest.mark.anyio
async def test_e2e_video_workflow(tmp_path: Path):
    mp4 = _make_mp4(tmp_path / "e2e.mp4", 4.0)
    orig_hash = hashlib.sha256(mp4.read_bytes()).hexdigest()

    # Match the audio fixture: isolated background speech, no overlapping turns.
    mock_turns = [
        {"start": 0.0, "end": 1.0, "speaker_id": "SPEAKER_00"},
        {"start": 1.0, "end": 2.0, "speaker_id": "SPEAKER_01"},
        {"start": 2.0, "end": 4.0, "speaker_id": "SPEAKER_00"},
    ]

    with patch("app.services.detection_service.detect_speech_segments", return_value=[{"start": 0.0, "end": 4.0}]), \
         patch("app.services.detection_service.diarize_audio", return_value=mock_turns):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
            with mp4.open("rb") as f:
                up = await ac.post("/api/v1/files/upload", files={"file": ("e2e.mp4", f, "video/mp4")})
            fid = up.json()["file_id"]

            ext = (await ac.post(f"/api/v1/files/{fid}/extract-audio")).json()
            for _ in range(50):
                er = (await ac.get(f"/api/v1/jobs/{ext['job_id']}")).json()
                if er["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.1)
            assert er["status"] == "completed"

            an = (await ac.post(f"/api/v1/files/{fid}/analyze")).json()
            for _ in range(30):
                jr = (await ac.get(f"/api/v1/jobs/{an['job_id']}")).json()
                if jr["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.05)
            assert jr["status"] == "completed"

            analysis = (await ac.get(f"/api/v1/files/{fid}/analysis")).json()
            iv_id = analysis["intervals"][0]["id"]
            review_response = await ac.put(
                f"/api/v1/files/{fid}/reviews/{iv_id}",
                json={"status": "approved_for_removal"},
            )
            assert review_response.status_code == 200
            plan = (await ac.post(f"/api/v1/files/{fid}/cut-plan/generate")).json()
            assert plan["validation_status"] == "valid"

            exp = (await ac.post(f"/api/v1/files/{fid}/export")).json()
            ejid = exp["job_id"]
            for _ in range(80):
                ejr = (await ac.get(f"/api/v1/files/{fid}/export/{ejid}")).json()
                if ejr["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.1)
            assert ejr["status"] == "completed"
            assert ejr["output_filename"] == "cleaned_video.mp4"

            dl = await ac.get(f"/api/v1/files/{fid}/export/{ejid}/download")
            assert dl.status_code == 200
            assert len(dl.content) > 0

            stored = settings.uploads_dir / fid / "e2e.mp4"
            assert hashlib.sha256(stored.read_bytes()).hexdigest() == orig_hash
