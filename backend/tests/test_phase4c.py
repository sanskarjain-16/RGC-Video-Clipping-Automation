from datetime import datetime, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.schemas.analysis import AnalysisResult, DetectionInterval, DominantSpeakerInfo, SpeakerSummary
from app.services.detection_service import save_analysis


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    yield


def _seed(file_id: str, intervals: list[DetectionInterval], duration: float = 20.0):
    save_analysis(
        AnalysisResult(
            file_id=file_id,
            duration=duration,
            speaker_count=2,
            dominant_speaker=DominantSpeakerInfo(
                speaker_id="SPEAKER_00", is_uncertain=False, reason="Dominant"
            ),
            speakers=[
                SpeakerSummary(speaker_id="SPEAKER_00", total_duration=10.0, turn_count=2, is_dominant=True),
                SpeakerSummary(speaker_id="SPEAKER_01", total_duration=5.0, turn_count=2, is_dominant=False),
            ],
            intervals=intervals,
            background_count=len(intervals),
            overlap_count=sum(1 for i in intervals if i.is_overlap),
            processing_time_seconds=1.0,
            analyzed_at=datetime.now(timezone.utc),
        )
    )


def test_cut_plan_merging_retained_and_stale():
    client = TestClient(app)
    fid = "33333333-3333-3333-3333-333333333333"
    _seed(
        fid,
        [
            DetectionInterval(id="iv-1", start=0.0, end=2.0, speaker_id="SPEAKER_01", classification="background", is_overlap=False, confidence="high", status="pending", reason="bg"),
            DetectionInterval(id="iv-2", start=2.0, end=4.0, speaker_id="SPEAKER_01", classification="background", is_overlap=False, confidence="high", status="pending", reason="bg"),
            DetectionInterval(id="iv-3", start=10.0, end=12.0, speaker_id="SPEAKER_01", classification="background", is_overlap=True, confidence="high", status="pending", reason="overlap"),
            DetectionInterval(id="iv-4", start=18.0, end=20.0, speaker_id="SPEAKER_01", classification="background", is_overlap=False, confidence="high", status="pending", reason="bg"),
            DetectionInterval(id="iv-pending", start=6.0, end=7.0, speaker_id="SPEAKER_01", classification="background", is_overlap=False, confidence="high", status="pending", reason="bg"),
            DetectionInterval(id="iv-reject", start=14.0, end=15.0, speaker_id="SPEAKER_01", classification="background", is_overlap=False, confidence="high", status="pending", reason="bg"),
        ],
    )

    # Empty plan initially
    p0 = client.post(f"/api/v1/files/{fid}/cut-plan/generate")
    assert p0.status_code == 200
    assert p0.json()["validation_status"] == "empty"
    assert p0.json()["total_retained_duration"] == 20.0

    # Approve only non-overlapping intervals; the overlap remains protected.
    client.put(f"/api/v1/files/{fid}/reviews/iv-1", json={"status": "approved_for_removal"})
    client.put(f"/api/v1/files/{fid}/reviews/iv-2", json={"status": "approved_for_removal"})
    overlap_response = client.put(
        f"/api/v1/files/{fid}/reviews/iv-3",
        json={"status": "approved_for_removal", "acknowledge_overlap": True},
    )
    assert overlap_response.status_code == 400
    client.put(f"/api/v1/files/{fid}/reviews/iv-4", json={"status": "approved_for_removal"})
    client.put(f"/api/v1/files/{fid}/reviews/iv-reject", json={"status": "rejected_keep"})

    # Previous plan should now be stale
    stale = client.get(f"/api/v1/files/{fid}/cut-plan")
    assert stale.json()["is_stale"] is True

    # Regenerate
    p1 = client.post(f"/api/v1/files/{fid}/cut-plan/generate")
    assert p1.status_code == 200
    d = p1.json()
    assert d["is_stale"] is False
    assert d["plan_version"] == 2
    assert d["validation_status"] == "valid"
    assert len(d["removal_ranges"]) == 2  # [0,4] and [18,20]; overlap [10,12] is protected
    assert d["total_removal_duration"] == 6.0
    assert d["total_retained_duration"] == 14.0
    assert d["warnings"] == []

    # Delete plan
    del_res = client.delete(f"/api/v1/files/{fid}/cut-plan")
    assert del_res.status_code == 200
    assert client.get(f"/api/v1/files/{fid}/cut-plan").status_code == 404


def test_cut_plan_full_removal_and_invalid_timestamps():
    client = TestClient(app)
    fid = "44444444-4444-4444-4444-444444444444"
    _seed(
        fid,
        [DetectionInterval(id="iv-full", start=0.0, end=10.0, speaker_id="SPEAKER_01", classification="background", is_overlap=False, confidence="high", status="pending", reason="bg")],
        duration=10.0,
    )
    client.put(f"/api/v1/files/{fid}/reviews/iv-full", json={"status": "approved_for_removal"})
    res = client.post(f"/api/v1/files/{fid}/cut-plan/generate")
    assert res.status_code == 200
    assert res.json()["validation_status"] == "full_removal_warning"
    assert res.json()["total_retained_duration"] == 0.0

    # Invalid timestamps (> duration)
    fid2 = "55555555-5555-5555-5555-555555555555"
    _seed(
        fid2,
        [DetectionInterval(id="iv-bad", start=0.0, end=25.0, speaker_id="SPEAKER_01", classification="background", is_overlap=False, confidence="high", status="pending", reason="bg")],
        duration=10.0,
    )
    client.put(f"/api/v1/files/{fid2}/reviews/iv-bad", json={"status": "approved_for_removal"})
    bad_res = client.post(f"/api/v1/files/{fid2}/cut-plan/generate")
    assert bad_res.status_code == 400
