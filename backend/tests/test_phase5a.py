import asyncio
import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path
import httpx
import pytest

from app.core.config import settings
from app.main import app
from app.schemas.analysis import AnalysisResult, DetectionInterval, DominantSpeakerInfo, SpeakerSummary
from app.services.detection_service import save_analysis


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


def _seed_analysis_and_approve(ac, file_id: str, duration: float = 4.0):
    save_analysis(
        AnalysisResult(
            file_id=file_id,
            duration=duration,
            speaker_count=2,
            dominant_speaker=DominantSpeakerInfo(speaker_id="SPEAKER_00", is_uncertain=False, reason="Dominant"),
            speakers=[
                SpeakerSummary(speaker_id="SPEAKER_00", total_duration=3.0, turn_count=2, is_dominant=True),
                SpeakerSummary(speaker_id="SPEAKER_01", total_duration=1.0, turn_count=1, is_dominant=False),
            ],
            intervals=[
                DetectionInterval(
                    id="iv-cut-1", start=1.0, end=2.0, speaker_id="SPEAKER_01",
                    classification="background", is_overlap=False, confidence="high",
                    status="pending", reason="non_dominant_speaker",
                )
            ],
            background_count=1,
            overlap_count=0,
            processing_time_seconds=0.5,
            analyzed_at=datetime.now(timezone.utc),
        )
    )


@pytest.mark.anyio
async def test_audio_export_and_original_integrity(tmp_path: Path):
    wav = _make_wav(tmp_path / "orig.wav", 4.0)
    orig_hash = hashlib.sha256(wav.read_bytes()).hexdigest()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
        with wav.open("rb") as f:
            up = await ac.post("/api/v1/files/upload", files={"file": ("orig.wav", f, "audio/wav")})
        fid = up.json()["file_id"]
        _seed_analysis_and_approve(ac, fid, 4.0)

        # Empty cut plan rejected
        await ac.post(f"/api/v1/files/{fid}/cut-plan/generate")
        empty_exp = await ac.post(f"/api/v1/files/{fid}/export")
        assert empty_exp.status_code == 400

        # Approve, generate plan, and export
        await ac.put(f"/api/v1/files/{fid}/reviews/iv-cut-1", json={"status": "approved_for_removal"})
        await ac.post(f"/api/v1/files/{fid}/cut-plan/generate")

        exp = await ac.post(f"/api/v1/files/{fid}/export")
        assert exp.status_code == 200
        jid = exp.json()["job_id"]

        for _ in range(50):
            jr = await ac.get(f"/api/v1/files/{fid}/export/{jid}")
            if jr.json()["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.1)

        assert jr.json()["status"] == "completed"
        assert abs(jr.json()["output_duration"] - 3.0) < 0.2

        dl = await ac.get(f"/api/v1/files/{fid}/export/{jid}/download")
        assert dl.status_code == 200
        assert len(dl.content) > 0

        # Original untouched
        stored = settings.uploads_dir / fid / "orig.wav"
        assert hashlib.sha256(stored.read_bytes()).hexdigest() == orig_hash


@pytest.mark.anyio
async def test_video_export_and_stale_rejection(tmp_path: Path):
    mp4 = _make_mp4(tmp_path / "orig.mp4", 4.0)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
        with mp4.open("rb") as f:
            up = await ac.post("/api/v1/files/upload", files={"file": ("orig.mp4", f, "video/mp4")})
        fid = up.json()["file_id"]
        _seed_analysis_and_approve(ac, fid, 4.0)

        await ac.put(f"/api/v1/files/{fid}/reviews/iv-cut-1", json={"status": "approved_for_removal"})
        await ac.post(f"/api/v1/files/{fid}/cut-plan/generate")

        # Mutate review -> plan becomes stale -> export rejected
        await ac.put(f"/api/v1/files/{fid}/reviews/iv-cut-1", json={"status": "rejected_keep"})
        stale_exp = await ac.post(f"/api/v1/files/{fid}/export")
        assert stale_exp.status_code == 400

        # Re-approve & regenerate -> export succeeds
        await ac.put(f"/api/v1/files/{fid}/reviews/iv-cut-1", json={"status": "approved_for_removal"})
        await ac.post(f"/api/v1/files/{fid}/cut-plan/generate")
        exp = await ac.post(f"/api/v1/files/{fid}/export")
        assert exp.status_code == 200
        jid = exp.json()["job_id"]

        for _ in range(80):
            jr = await ac.get(f"/api/v1/files/{fid}/export/{jid}")
            if jr.json()["status"] in ("completed", "failed"):
                break
            await asyncio.sleep(0.1)

        assert jr.json()["status"] == "completed"
        assert jr.json()["output_filename"] == "cleaned_video.mp4"
        assert abs(jr.json()["output_duration"] - 3.0) < 0.5
